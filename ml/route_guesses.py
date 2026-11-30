"""
Collects (prediction, real answer) pairs for whole routes, live in SUMO.

When a car enters a road, we predict the time until it finishes each of
its next roads (up to 10), exactly as we will for an ambulance. Then we
watch the car and record the real (ambulance-style) times.

Used twice:
  - by ml/calibrate.py on one run, to learn how wrong the ranges are
  - by experiments/eta_range_check.py on another run, to check the fix
"""

import random

import libsumo as sumo

import config
from ml.features import ambulance_style_time
from ml.predict_eta import EtaModel
from simulation.car_watcher import CarWatcher
from simulation.make_traffic import write_trips
from simulation.road_watcher import RoadWatcher
from simulation.sumo_network import build_network, edge_lookup, find_signal_nodes
from simulation.sumo_runner import start_simulation, stop_simulation

ROADS_AHEAD = 10
MAX_TRACKED = 150         # cars watched at the same time
TRACK_CHANCE = 0.05       # chance of picking a car when it enters a road
WARM_UP_SECONDS = 600     # let traffic build up first


def start_tracking(car, edge, now, model, roads, signal_nodes, road_watcher):
    route = sumo.vehicle.getRoute(car)
    position = sumo.vehicle.getRouteIndex(car)
    # Skip the route's last road: cars stop part-way along it.
    last = min(position + ROADS_AHEAD, len(route) - 1)
    upcoming = list(route[position:last])
    if len(upcoming) < 3 or upcoming[0] != edge:
        return None

    snapshot = road_watcher.latest()
    route_input = []
    for upcoming_edge in upcoming:
        road = roads[upcoming_edge]
        route_input.append((road, road.to_id in signal_nodes, snapshot[upcoming_edge]))

    return {
        "edges": upcoming,
        "next": 0,              # which upcoming road we are waiting for it to finish
        "elapsed": 0.0,         # ambulance-style seconds so far
        "predicted": model.predict_route(route_input, now),
    }


# Runs one simulation. Returns a list of (predicted dict, real seconds).
def collect(city, seed):
    model = EtaModel(city)
    net_file = build_network(city)
    trips_file = write_trips(city, seed)
    roads = edge_lookup(city)
    signal_nodes = find_signal_nodes(city)
    road_watcher = RoadWatcher(list(roads.keys()))
    car_watcher = CarWatcher()
    rng = random.Random(seed)

    tracked = {}
    pairs = []

    start_simulation(net_file, trips_file, seed)
    for step in range(config.SIM_SECONDS):
        sumo.simulationStep()
        now = sumo.simulation.getTime()
        road_watcher.update(now)

        for car in sumo.simulation.getStartingTeleportIDList():
            if car in tracked:
                del tracked[car]

        for finished in car_watcher.update(now):
            car = finished.car

            if car in tracked:
                info = tracked[car]
                if finished.edge != info["edges"][info["next"]]:
                    del tracked[car]   # went a different way; stop watching
                else:
                    road = roads[finished.edge]
                    info["elapsed"] = info["elapsed"] + ambulance_style_time(
                        finished.time_on_road, finished.stopped_seconds,
                        road.to_id in signal_nodes)
                    pairs.append((info["predicted"][info["next"]], info["elapsed"]))
                    info["next"] = info["next"] + 1
                    if info["next"] == len(info["edges"]):
                        del tracked[car]

            if (car not in tracked and now >= WARM_UP_SECONDS
                    and len(tracked) < MAX_TRACKED and rng.random() < TRACK_CHANCE):
                info = start_tracking(car, finished.next_edge, now, model,
                                      roads, signal_nodes, road_watcher)
                if info is not None:
                    tracked[car] = info

        if step % 900 == 0:
            print("  seed %d: minute %d, watching %d cars, %d answers so far"
                  % (seed, step // 60, len(tracked), len(pairs)))
    stop_simulation()
    return pairs
