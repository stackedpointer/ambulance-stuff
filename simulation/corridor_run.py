"""
Runs ambulances through the traffic simulator with a green corridor.

One run = 1.5 hours of everyday traffic, plus an ambulance trip every
few minutes. For each ambulance:
  1. Route it with A* using LIVE traffic (road speeds from the last snapshot).
  2. Every few seconds, predict when it reaches each light ahead
     (ML middle guess + calibrated range).
  3. Turn those predictions into green windows and switch the lights.
  4. Record its trip time, and how long it sat waiting at red lights.

mode is "none" (no help), "fixed" (fixed margins) or "ours" (ranges).

At the end, SUMO's trip report gives every normal car's delay, so we
can measure the cost to everyone else.
"""

import os
import random
import xml.etree.ElementTree as ElementTree

import libsumo as sumo

import config
from city.geo import distance_meters
from ml.calibrate import load_calibrator
from ml.predict_eta import EtaModel
from search.astar import astar
from signals.green_corridor import GreenCorridor, clock
from signals.windows import plan_window
from simulation.make_traffic import write_trips
from simulation.road_watcher import RoadWatcher
from simulation.sumo_network import (build_network, edge_id, edge_lookup,
                                     find_signal_nodes, network_folder, node_name)
from simulation.sumo_runner import start_simulation, stop_simulation, is_normal_road

STOPPED_SPEED = 0.1
NEAR_LIGHT_METERS = 30   # stopped this close to a light = waiting at the light


# Ambulance trips for one run: (depart second, start node, goal node).
# Same seed -> same trips, so every mode gets the same emergencies.
def plan_ambulance_trips(city, seed):
    rng = random.Random(seed + 1000)
    nodes = city.all_node_ids()
    trips = []
    depart = 600
    while depart <= config.SIM_SECONDS - 900:
        for attempt in range(50):
            start = rng.choice(nodes)
            goal = rng.choice(nodes)
            a = city.intersections[start]
            b = city.intersections[goal]
            if distance_meters(a.lat, a.lon, b.lat, b.lon) >= config.AMBULANCE_MIN_TRIP_METERS:
                break
        trips.append((depart, start, goal))
        depart = depart + config.AMBULANCE_EVERY_SECONDS
    return trips


# Sets each road's congestion from the latest snapshot, so A* routes
# around slow roads. congestion = speed limit / current speed (1 to 5).
def use_live_traffic(roads, snapshot):
    for edge in roads:
        road = roads[edge]
        cars, mean_speed, stopped = snapshot[edge]
        limit = road.speed_kmh / 3.6
        if mean_speed < 0.5:
            mean_speed = 0.5
        congestion = limit / mean_speed
        if congestion < 1:
            congestion = 1
        if congestion > 5:
            congestion = 5
        road.congestion = congestion


class Ambulance:
    def __init__(self, name, depart, edges, signals):
        self.name = name
        self.depart = depart
        self.edges = edges          # SUMO edge ids, in order
        self.signals = signals      # list of (route index, light id, incoming edge)
        self.index = 0              # which road it is on now
        self.last_plan = -1000
        self.moving = False
        self.stopped_seconds = 0
        self.light_wait_seconds = 0  # stopped near a light (the thing we want to avoid)
        self.light_stops = 0         # number of times it stopped at a light
        self.trip_time = None


class CorridorRun:
    # ambulance_trips: give your own list instead of the usual one every 5 min.
    # stop_when_done: end the run as soon as every ambulance has arrived.
    def __init__(self, city, seed, mode, confidence=config.CONFIDENCE, verbose=False,
                 ambulance_trips=None, stop_when_done=False):
        self.city = city
        self.ambulance_trips = ambulance_trips
        self.stop_when_done = stop_when_done
        self.seed = seed
        self.mode = mode
        self.confidence = confidence
        self.verbose = verbose
        self.roads = edge_lookup(city)
        self.signal_nodes = find_signal_nodes(city)
        self.corridor = GreenCorridor()
        self.ambulances = []    # all of them
        self.active = {}        # name -> Ambulance, still driving
        if mode != "none":
            self.model = EtaModel(city)
            self.calibrator = load_calibrator(city)

    def log(self, text):
        if self.verbose:
            print(text)

    def launch(self, now, start, goal, road_watcher):
        use_live_traffic(self.roads, road_watcher.latest())
        travel_time, path, work = astar(self.city, start, goal)
        edges = []
        for index in range(len(path) - 1):
            edges.append(edge_id(path[index], path[index + 1]))

        light_ids = set(sumo.trafficlight.getIDList())
        signals = []
        for index in range(len(edges) - 1):   # not the last road: it stops there
            road = self.roads[edges[index]]
            light = node_name(road.to_id)
            if road.to_id in self.signal_nodes and light in light_ids:
                signals.append((index, light, edges[index]))

        name = "AMB-%d" % (len(self.ambulances) + 1)
        try:
            sumo.route.add("route_" + name, edges)
            sumo.vehicle.add(name, "route_" + name, typeID="ambulance")
        except Exception as error:
            self.log("%s  could not add %s: %s" % (clock(now), name, error))
            return
        ambulance = Ambulance(name, now, edges, signals)
        self.ambulances.append(ambulance)
        self.active[name] = ambulance
        self.log("%s  SENT    %s: A* route with %d road pieces and %d traffic lights (A* guess %.0f s)"
                 % (clock(now), name, len(edges), len(signals), travel_time))

    # Predict arrival at each light ahead and update its green window.
    def replan(self, ambulance, now, road_watcher):
        edge = ambulance.edges[ambulance.index]
        position = sumo.vehicle.getLanePosition(ambulance.name)
        fraction_left = 1 - position / self.roads[edge].length_m
        if fraction_left < 0:
            fraction_left = 0

        # Only the next few lights matter now (later ones are re-planned
        # as the ambulance gets closer), so predict only up to them.
        lights_ahead = []
        for route_index, light, incoming_edge in ambulance.signals:
            if route_index >= ambulance.index and len(lights_ahead) < config.LIGHTS_PLANNED_AHEAD:
                lights_ahead.append((route_index, light, incoming_edge))
        if len(lights_ahead) == 0:
            return
        last_index = lights_ahead[-1][0]

        snapshot = road_watcher.latest()
        route_input = []
        for upcoming in ambulance.edges[ambulance.index:last_index + 1]:
            road = self.roads[upcoming]
            route_input.append((road, road.to_id in self.signal_nodes, snapshot[upcoming]))
        guesses = self.model.predict_route(route_input, now, fraction_left)

        for route_index, light, incoming_edge in lights_ahead:
            guess = guesses[route_index - ambulance.index]
            low, high = self.calibrator.calibrated_range(guess, self.confidence)
            start, end = plan_window(self.mode, now, guess["mid"], low, high)
            road = self.roads[incoming_edge]
            label = road.name if road.name != "" else "an unnamed " + road.road_type + " road"
            self.corridor.set_window(light, ambulance.name, incoming_edge, start, end, now, label)

    def follow(self, ambulance, now, road_watcher):
        edge = sumo.vehicle.getRoadID(ambulance.name)
        speed = sumo.vehicle.getSpeed(ambulance.name)

        # Moved onto a new road? Then it has passed the light behind it.
        if is_normal_road(edge) and edge != ambulance.edges[ambulance.index]:
            new_index = ambulance.edges.index(edge, ambulance.index)
            for route_index, light, incoming_edge in ambulance.signals:
                if ambulance.index <= route_index < new_index:
                    self.corridor.ambulance_passed(light, now)
            ambulance.index = new_index

        if speed < STOPPED_SPEED:
            ambulance.stopped_seconds = ambulance.stopped_seconds + 1
            if is_normal_road(edge):
                road = self.roads[edge]
                position = sumo.vehicle.getLanePosition(ambulance.name)
                near_light = road.length_m - position < NEAR_LIGHT_METERS
                if near_light and road.to_id in self.signal_nodes:
                    ambulance.light_wait_seconds = ambulance.light_wait_seconds + 1
                    if ambulance.moving:
                        ambulance.light_stops = ambulance.light_stops + 1
                        self.log("%s  STOPPED %s at a red light" % (clock(now), ambulance.name))
            ambulance.moving = False
        else:
            ambulance.moving = True

        if self.mode != "none" and now - ambulance.last_plan >= config.REPLAN_EVERY_SECONDS:
            self.replan(ambulance, now, road_watcher)
            ambulance.last_plan = now

    def run(self):
        net_file = build_network(self.city)
        trips_file = write_trips(self.city, self.seed)
        folder = network_folder(self.city)
        run_name = "%s%d_seed%d" % (self.mode, int(self.confidence * 100), self.seed)
        tripinfo_file = os.path.join(folder, "tripinfo_" + run_name + ".xml")
        road_watcher = RoadWatcher(list(self.roads.keys()))
        if self.ambulance_trips is None:
            pending = plan_ambulance_trips(self.city, self.seed)
        else:
            pending = list(self.ambulance_trips)

        start_simulation(net_file, trips_file, self.seed, ["--tripinfo-output", tripinfo_file])
        sumo.vehicletype.copy("car", "ambulance")
        sumo.vehicletype.setVehicleClass("ambulance", "emergency")
        sumo.vehicletype.setSpeedDeviation("ambulance", 0)
        sumo.vehicletype.setColor("ambulance", (255, 0, 0, 255))

        for step in range(config.SIM_SECONDS + config.DRAIN_SECONDS):
            sumo.simulationStep()
            now = sumo.simulation.getTime()
            road_watcher.update(now)

            while len(pending) > 0 and pending[0][0] <= now:
                depart, start, goal = pending.pop(0)
                self.launch(now, start, goal, road_watcher)

            arrived = set(sumo.simulation.getArrivedIDList())
            for name in list(self.active.keys()):
                ambulance = self.active[name]
                if name in arrived:
                    ambulance.trip_time = now - ambulance.depart
                    del self.active[name]
                    self.log("%s  ARRIVED %s: %d s trip, %d s waiting at lights (%d stops)"
                             % (clock(now), name, ambulance.trip_time,
                                ambulance.light_wait_seconds, ambulance.light_stops))
                    continue
                self.follow(ambulance, now, road_watcher)

            self.corridor.update(now)
            for event in self.corridor.events:
                self.log(event)
            self.corridor.events = []

            if self.stop_when_done and len(pending) == 0 and len(self.active) == 0:
                break

        stop_simulation()
        return self.results(tripinfo_file)

    def results(self, tripinfo_file):
        car_delays = {}
        tree = ElementTree.parse(tripinfo_file)
        for trip in tree.getroot():
            if not trip.get("id").startswith("AMB-"):
                car_delays[trip.get("id")] = float(trip.get("timeLoss"))

        finished = []
        for ambulance in self.ambulances:
            if ambulance.trip_time is not None:
                finished.append(ambulance)
        return {
            "ambulances": finished,
            "car_delays": car_delays,
            "held_seconds": self.corridor.held_seconds,
            "windows_used": self.corridor.windows_used,
        }
