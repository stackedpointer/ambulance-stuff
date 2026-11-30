"""
Live check of the arrival-time ranges on whole routes.

This is the test that matters for green windows: when a car enters a road,
we predict the time until it finishes each of its next roads (up to 10),
exactly as we will for an ambulance. Then we watch the car and see if the
real times land inside the predicted ranges.

It runs on a NEW simulator run (CHECK_SEED) the model has never seen.

Results are grouped by how far ahead the prediction was. For each group:
  - how often the real time was inside the range (aim: about 80%)
  - how wide the range was
for both ways of adding up ranges ("add up" and "square-root rule").

Run:  python -m experiments.eta_range_check
"""

import os
import random

import libsumo as sumo

import config
from city.load_map import get_city
from ml.predict_eta import EtaModel
from simulation.make_traffic import write_trips
from simulation.road_watcher import RoadWatcher
from simulation.sumo_network import build_network, edge_lookup, find_signal_nodes
from simulation.sumo_runner import start_simulation, stop_simulation, is_normal_road

ROADS_AHEAD = 10
MAX_TRACKED = 150         # cars watched at the same time
TRACK_CHANCE = 0.05       # chance of picking a car when it enters a road
WARM_UP_SECONDS = 600     # let traffic build up first

# Groups by how far ahead the prediction was (seconds).
HORIZON_GROUPS = [(0, 60), (60, 120), (120, 240), (240, 480), (480, 100000)]


def start_tracking(car, edge, now, model, roads, signal_nodes, watcher):
    route = sumo.vehicle.getRoute(car)
    position = sumo.vehicle.getRouteIndex(car)
    # Skip the route's last road: cars stop part-way along it.
    last = min(position + ROADS_AHEAD, len(route) - 1)
    upcoming = list(route[position:last])
    if len(upcoming) < 3 or upcoming[0] != edge:
        return None

    snapshot = watcher.latest()
    route_input = []
    for upcoming_edge in upcoming:
        road = roads[upcoming_edge]
        route_input.append((road, road.to_id in signal_nodes, snapshot[upcoming_edge]))

    return {
        "start": now,
        "edges": upcoming,
        "next": 0,                 # index of the road we are waiting for the car to finish
        "predicted": model.predict_route(route_input, now),
        "actual": [],
    }


def group_name(horizon):
    for low, high in HORIZON_GROUPS:
        if low <= horizon < high:
            return low, high
    return HORIZON_GROUPS[-1]


def run_check(city):
    model = EtaModel(city)
    net_file = build_network(city)
    trips_file = write_trips(city, config.CHECK_SEED)
    roads = edge_lookup(city)
    signal_nodes = find_signal_nodes(city)
    watcher = RoadWatcher(list(roads.keys()))
    rng = random.Random(config.CHECK_SEED)

    current_road = {}
    tracked = {}       # car -> tracking info
    finished = []      # (horizon, predicted dict) for every road we checked

    start_simulation(net_file, trips_file, config.CHECK_SEED)
    for step in range(config.SIM_SECONDS):
        sumo.simulationStep()
        now = sumo.simulation.getTime()
        watcher.update(now)

        for car in sumo.simulation.getStartingTeleportIDList():
            if car in tracked:
                del tracked[car]

        for car in sumo.vehicle.getIDList():
            edge = sumo.vehicle.getRoadID(car)
            if not is_normal_road(edge):
                continue
            if car not in current_road:
                current_road[car] = edge
                continue
            if edge == current_road[car]:
                continue

            # The car just finished old_edge and entered edge.
            old_edge = current_road[car]
            current_road[car] = edge

            if car in tracked:
                info = tracked[car]
                if old_edge != info["edges"][info["next"]]:
                    del tracked[car]   # car went a different way; stop watching it
                else:
                    horizon = now - info["start"]
                    finished.append((horizon, info["predicted"][info["next"]]))
                    info["next"] = info["next"] + 1
                    if info["next"] == len(info["edges"]):
                        del tracked[car]

            if (car not in tracked and now >= WARM_UP_SECONDS
                    and len(tracked) < MAX_TRACKED and rng.random() < TRACK_CHANCE):
                info = start_tracking(car, edge, now, model, roads, signal_nodes, watcher)
                if info is not None:
                    tracked[car] = info

        if step % 900 == 0:
            print("  minute %d: watching %d cars, %d road ends checked"
                  % (step // 60, len(tracked), len(finished)))
    stop_simulation()
    return finished


def summarise(finished, city):
    lines = []
    lines.append("Live route check on simulator run %d (%s), %d road ends checked"
                 % (config.CHECK_SEED, city.name, len(finished)))
    lines.append("Aim: real time inside the range about %.0f%% of the time"
                 % (100 * (config.HIGH_QUANTILE - config.LOW_QUANTILE)))
    lines.append("")
    lines.append("(lean > 0 means the real trip was slower than the middle guess)")
    lines.append("")
    lines.append("how far ahead |   count | middle error |   lean   |  add-up: inside / width | sqrt rule: inside / width")

    for low_edge, high_edge in HORIZON_GROUPS:
        count = 0
        error_total = 0.0
        lean_total = 0.0
        add_inside = 0
        add_width = 0.0
        sqrt_inside = 0
        sqrt_width = 0.0
        for horizon, guess in finished:
            if not (low_edge <= horizon < high_edge):
                continue
            count = count + 1
            error_total = error_total + abs(guess["mid"] - horizon)
            lean_total = lean_total + (horizon - guess["mid"])
            if guess["add_low"] <= horizon <= guess["add_high"]:
                add_inside = add_inside + 1
            if guess["sqrt_low"] <= horizon <= guess["sqrt_high"]:
                sqrt_inside = sqrt_inside + 1
            add_width = add_width + (guess["add_high"] - guess["add_low"])
            sqrt_width = sqrt_width + (guess["sqrt_high"] - guess["sqrt_low"])

        if count == 0:
            continue
        if high_edge >= 100000:
            label = "%d s +" % low_edge
        else:
            label = "%d-%d s" % (low_edge, high_edge)
        lines.append("%13s | %7d | %10.1f s | %6.1f s | %10.1f%% / %6.1f s | %12.1f%% / %6.1f s"
                     % (label, count, error_total / count, lean_total / count,
                        100 * add_inside / count, add_width / count,
                        100 * sqrt_inside / count, sqrt_width / count))
    return "\n".join(lines)


def main():
    city = get_city()
    finished = run_check(city)
    text = summarise(finished, city)
    print()
    print(text)
    os.makedirs(config.RESULTS_FOLDER, exist_ok=True)
    file_path = os.path.join(config.RESULTS_FOLDER, "eta_range_check_" + city.name + ".txt")
    with open(file_path, "w") as f:
        f.write(text + "\n")
    print("Saved:", file_path)


if __name__ == "__main__":
    main()
