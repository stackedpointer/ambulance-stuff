"""
Plays out the emergency scenario in the traffic simulator.

Each ambulance goes through:
    free -> driving to the scene -> on scene -> driving to hospital -> handover -> free

Every second of simulated time:
  1. New calls join the waiting queue (most urgent first).
  2. Waiting calls get the closest free ambulance (one backwards Dijkstra).
  3. Driving ambulances: every 5 s, predict when they reach each light ahead
     (ML range) and set green windows; note any stop at a red light.
  4. After the scene, pick the hospital with the lowest drive + waiting time.

Routing always uses live traffic: each road's slowness comes from the
latest snapshot of the simulator.
"""

import libsumo as sumo

import config
from dispatch.dispatcher import CallQueue, choose_hospital, closest_free_ambulance
from dispatch.show_routes import route_summary
from ml.calibrate import load_calibrator
from ml.predict_eta import EtaModel
from signals.green_corridor import GreenCorridor, clock, plan_window
from simulation.make_traffic import write_trips
from simulation.road_watcher import RoadWatcher
from simulation.sumo_network import build_network, edge_id, edge_lookup, find_signal_nodes, node_name
from simulation.sumo_runner import start_simulation, stop_simulation, is_normal_road

STOPPED_SPEED = 0.1      # m/s
NEAR_LIGHT_METERS = 30   # stopped this close to a light = waiting at a red light


# Each road's congestion = speed limit / current speed (between 1 and 5).
def use_live_traffic(roads, snapshot):
    for edge in roads:
        road = roads[edge]
        mean_speed = max(snapshot[edge][1], 0.5)
        road.congestion = min(max((road.speed_kmh / 3.6) / mean_speed, 1), 5)


def minutes(seconds):
    return "%.1f min" % (seconds / 60)


class Ambulance:
    def __init__(self, name, station, node):
        self.name = name
        self.place = station        # name of where it is while free
        self.node = node            # junction where it is while free
        self.state = "free"
        self.emergency = None
        self.busy_until = None      # end of on-scene / handover time
        # The drive in progress:
        self.sumo_id = None
        self.edges = []
        self.lights = []            # (route index, light id, incoming edge)
        self.index = 0
        self.last_plan = -1000
        self.moving = False


class ScenarioRun:
    def __init__(self, city, scenario):
        self.city = city
        self.scenario = scenario
        self.roads = edge_lookup(city)
        self.signal_nodes = find_signal_nodes(city)
        self.model = EtaModel(city)
        self.calibrator = load_calibrator(city)
        self.corridor = GreenCorridor()
        self.queue = CallQueue()
        self.legs = []              # (ambulance, emergency number, "scene"/"hospital", path) for the map
        self.ambulances = []
        for station, node in scenario.stations:
            name = "AMB-%d" % (len(self.ambulances) + 1)
            self.ambulances.append(Ambulance(name, station, node))

    # ----------------------------------------------------------------
    # Starting a drive
    # ----------------------------------------------------------------
    def start_drive(self, ambulance, path, leg, now):
        emergency = ambulance.emergency
        km, roads_text = route_summary(self.city, path)
        print("            route: %s (%.1f km)" % (roads_text, km))
        self.legs.append((ambulance.name, emergency.number, leg, path))

        ambulance.state = "to_" + leg
        if len(path) < 2:
            self.arrived(ambulance, now)    # already there
            return

        ambulance.edges = []
        for index in range(len(path) - 1):
            ambulance.edges.append(edge_id(path[index], path[index + 1]))
        ambulance.lights = []
        light_ids = set(sumo.trafficlight.getIDList())
        for index in range(len(ambulance.edges) - 1):   # it stops on the last road
            road = self.roads[ambulance.edges[index]]
            if road.to_id in self.signal_nodes and node_name(road.to_id) in light_ids:
                ambulance.lights.append((index, node_name(road.to_id), ambulance.edges[index]))

        ambulance.sumo_id = "%s-%d-%s" % (ambulance.name, emergency.number, leg)
        ambulance.index = 0
        ambulance.last_plan = -1000
        ambulance.moving = False
        sumo.route.add("route-" + ambulance.sumo_id, ambulance.edges)
        sumo.vehicle.add(ambulance.sumo_id, "route-" + ambulance.sumo_id, typeID="ambulance")

    def dispatch_waiting_calls(self, now, snapshot):
        while len(self.queue) > 0:
            free = self.free_ambulances()
            if len(free) == 0:
                return
            emergency = self.queue.peek()
            use_live_traffic(self.roads, snapshot)
            found = closest_free_ambulance(self.city, emergency.node, free)
            if found is None:
                return
            self.queue.pop()
            ambulance, seconds, path = found
            ambulance.emergency = emergency
            emergency.ambulance = ambulance.name
            emergency.dispatched_at = now
            print("%s  DISPATCH %s from %s to call %d (about %s away)"
                  % (clock(now), ambulance.name, ambulance.place, emergency.number, minutes(seconds)))
            self.start_drive(ambulance, path, "scene", now)

    def go_to_hospital(self, ambulance, now, snapshot):
        emergency = ambulance.emergency
        use_live_traffic(self.roads, snapshot)
        hospital, path, options = choose_hospital(self.city, emergency.node, emergency.kind,
                                                  self.scenario.hospitals)
        print("%s  HOSPITAL choice for call %d (%s):" % (clock(now), emergency.number, emergency.kind))
        for option, drive, wait in options:
            print("            %-30s drive %s + wait %s = %s"
                  % (option.name, minutes(drive), minutes(wait), minutes(drive + wait)))
        print("            -> %s" % hospital.name)
        emergency.hospital = hospital.name
        hospital.wait_minutes = hospital.wait_minutes + config.EXTRA_WAIT_PER_PATIENT_MIN
        ambulance.node = hospital.node
        ambulance.place = hospital.name
        self.start_drive(ambulance, path, "hospital", now)

    # ----------------------------------------------------------------
    # While driving
    # ----------------------------------------------------------------
    def arrived(self, ambulance, now):
        emergency = ambulance.emergency
        if ambulance.state == "to_scene":
            emergency.at_scene_at = now
            ambulance.state = "on_scene"
            ambulance.busy_until = now + config.ON_SCENE_SECONDS
            print("%s  AT SCENE %s reached call %d, %s after the call"
                  % (clock(now), ambulance.name, emergency.number, minutes(now - emergency.call_time)))
        else:
            emergency.at_hospital_at = now
            ambulance.state = "handover"
            ambulance.busy_until = now + config.HANDOVER_SECONDS
            print("%s  HOSPITAL %s delivered call %d's patient to %s, %s after the call"
                  % (clock(now), ambulance.name, emergency.number, emergency.hospital,
                     minutes(now - emergency.call_time)))

    # Predict when the ambulance reaches each of the next few lights; set their windows.
    def replan(self, ambulance, now, snapshot):
        lights_ahead = []
        for light in ambulance.lights:
            if light[0] >= ambulance.index and len(lights_ahead) < config.LIGHTS_PLANNED_AHEAD:
                lights_ahead.append(light)
        if len(lights_ahead) == 0:
            return

        edge = ambulance.edges[ambulance.index]
        fraction_left = max(1 - sumo.vehicle.getLanePosition(ambulance.sumo_id) / self.roads[edge].length_m, 0)
        route_input = []
        for upcoming in ambulance.edges[ambulance.index:lights_ahead[-1][0] + 1]:
            road = self.roads[upcoming]
            route_input.append((road, road.to_id in self.signal_nodes, snapshot[upcoming]))
        guesses = self.model.predict_route(route_input, now, fraction_left)

        for route_index, light, incoming_edge in lights_ahead:
            low, high = self.calibrator.calibrated_range(guesses[route_index - ambulance.index], config.CONFIDENCE)
            start, end = plan_window(now, low, high)
            road = self.roads[incoming_edge]
            label = road.name if road.name != "" else "a " + road.road_type + " road"
            self.corridor.set_window(light, ambulance.name, ambulance.emergency.priority,
                                     incoming_edge, start, end, now, label)

    def follow(self, ambulance, now, snapshot):
        edge = sumo.vehicle.getRoadID(ambulance.sumo_id)

        # Moved onto a new road? Then it has passed the lights behind it.
        if is_normal_road(edge) and edge != ambulance.edges[ambulance.index]:
            new_index = ambulance.edges.index(edge, ambulance.index)
            for route_index, light, incoming_edge in ambulance.lights:
                if ambulance.index <= route_index < new_index:
                    self.corridor.ambulance_passed(light, ambulance.name, now)
            ambulance.index = new_index

        if sumo.vehicle.getSpeed(ambulance.sumo_id) >= STOPPED_SPEED:
            ambulance.moving = True
        else:
            if ambulance.moving and is_normal_road(edge):
                road = self.roads[edge]
                distance_left = road.length_m - sumo.vehicle.getLanePosition(ambulance.sumo_id)
                if road.to_id in self.signal_nodes and distance_left < NEAR_LIGHT_METERS:
                    ambulance.emergency.light_stops = ambulance.emergency.light_stops + 1
                    print("%s  STOPPED  %s at a red light" % (clock(now), ambulance.name))
            ambulance.moving = False

        if now - ambulance.last_plan >= config.REPLAN_EVERY_SECONDS:
            self.replan(ambulance, now, snapshot)
            ambulance.last_plan = now

    # ----------------------------------------------------------------
    # Main loop
    # ----------------------------------------------------------------
    def free_ambulances(self):
        free = []
        for ambulance in self.ambulances:
            if ambulance.state == "free":
                free.append(ambulance)
        return free

    def all_done(self):
        for emergency in self.scenario.emergencies:
            if emergency.at_hospital_at is None:
                return False
        return True

    def run(self):
        net_file = build_network(self.city)
        trips_file = write_trips(self.city, config.DEMO_SEED)
        road_watcher = RoadWatcher(list(self.roads.keys()))
        calls = list(self.scenario.emergencies)   # in the order they are called (as in the file)
        print("Simulating normal traffic until the first call at %s ..." % clock(calls[0].call_time))

        start_simulation(net_file, trips_file, config.DEMO_SEED)
        sumo.vehicletype.copy("car", "ambulance")
        sumo.vehicletype.setVehicleClass("ambulance", "emergency")
        sumo.vehicletype.setSpeedDeviation("ambulance", 0)

        for step in range(config.SCENARIO_TIME_LIMIT):
            sumo.simulationStep()
            now = sumo.simulation.getTime()
            road_watcher.update(now)
            snapshot = road_watcher.latest()

            while len(calls) > 0 and calls[0].call_time <= now:
                emergency = calls.pop(0)
                print()
                print("%s  CALL %d   %s at %s (priority P%d)"
                      % (clock(now), emergency.number, emergency.kind, emergency.place, emergency.priority))
                self.queue.add(emergency)
                if len(self.free_ambulances()) == 0:
                    print("            no free ambulance - call waits in the queue (%d waiting)" % len(self.queue))
            self.dispatch_waiting_calls(now, snapshot)

            arrived = set(sumo.simulation.getArrivedIDList())
            for ambulance in self.ambulances:
                if ambulance.state in ["to_scene", "to_hospital"]:
                    if ambulance.sumo_id in arrived:
                        self.arrived(ambulance, now)
                    else:
                        self.follow(ambulance, now, snapshot)
                elif ambulance.state == "on_scene" and now >= ambulance.busy_until:
                    self.go_to_hospital(ambulance, now, snapshot)
                elif ambulance.state == "handover" and now >= ambulance.busy_until:
                    ambulance.state = "free"
                    print("%s  FREE     %s is free again at %s" % (clock(now), ambulance.name, ambulance.place))

            self.corridor.update(now)
            for event in self.corridor.events:
                print(event)
            self.corridor.events = []

            if self.all_done():
                break
        stop_simulation()
