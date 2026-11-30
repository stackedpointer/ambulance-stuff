"""
Records training data for the arrival-time model.

We run the traffic simulator and watch every car. Each time a car moves
from one road onto the next, we know exactly how long the road took.
That becomes training rows: "this road, in these conditions, took X s".

For one trip along one road we make several rows, one per lookahead
(0 s, 60 s, 120 s ...). The lookahead row uses the snapshot taken that
many seconds BEFORE the car entered the road. This teaches the model
how much less certain it should be when predicting further ahead.

Run:  python -m ml.make_dataset
"""

import csv
import os

import libsumo as sumo

import config
from city.load_map import get_city
from ml.features import FEATURE_NAMES, make_feature_row
from simulation.make_traffic import write_trips
from simulation.road_watcher import RoadWatcher
from simulation.sumo_network import build_network, edge_lookup, find_signal_nodes
from simulation.sumo_runner import start_simulation, stop_simulation, is_normal_road

EXTRA_COLUMNS = ["travel_time_s", "edge", "car", "enter_second", "seed"]


def dataset_path(graph, seed):
    folder = os.path.join(config.TRAINING_FOLDER, graph.name)
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "roads_seed%d.csv" % seed)


# Makes one training row per lookahead for one finished road trip.
def rows_for_trip(road, ends_at_signal, watcher, enter_second, travel_time, edge, car, seed):
    rows = []
    for lookahead in config.LOOKAHEADS_SECONDS:
        snapshot = watcher.snapshot_at(enter_second - lookahead)
        if snapshot is None:
            continue  # too early in the simulation for this lookahead
        features = make_feature_row(road, ends_at_signal, snapshot[edge], lookahead, enter_second)
        rows.append(features + [travel_time, edge, car, enter_second, seed])
    return rows


def record_one_run(graph, seed):
    net_file = build_network(graph)
    trips_file = write_trips(graph, seed)
    roads = edge_lookup(graph)
    signal_nodes = find_signal_nodes(graph)
    watcher = RoadWatcher(list(roads.keys()))

    current_road = {}   # car -> road it is on now
    entered_at = {}     # car -> second it entered that road (None = don't trust it)
    all_rows = []

    start_simulation(net_file, trips_file, seed)
    for step in range(config.SIM_SECONDS):
        sumo.simulationStep()
        now = sumo.simulation.getTime()
        watcher.update(now)

        # A car that gets "teleported" (stuck too long) gives a fake time, so drop it.
        for car in sumo.simulation.getStartingTeleportIDList():
            entered_at[car] = None

        for car in sumo.vehicle.getIDList():
            edge = sumo.vehicle.getRoadID(car)
            if not is_normal_road(edge):
                continue  # inside a junction: still counts as the previous road

            if car not in current_road:
                # First road: the car started part-way along it, so skip it.
                current_road[car] = edge
                entered_at[car] = None
                continue

            if edge != current_road[car]:
                old_edge = current_road[car]
                if entered_at[car] is not None:
                    road = roads[old_edge]
                    travel_time = now - entered_at[car]
                    rows = rows_for_trip(road, road.to_id in signal_nodes, watcher,
                                         entered_at[car], travel_time, old_edge, car, seed)
                    all_rows.extend(rows)
                current_road[car] = edge
                entered_at[car] = now

        if step % 900 == 0:
            print("  seed %d: minute %d, %d cars driving, %d rows so far"
                  % (seed, step // 60, sumo.vehicle.getIDCount(), len(all_rows)))
    stop_simulation()

    file_path = dataset_path(graph, seed)
    with open(file_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(FEATURE_NAMES + EXTRA_COLUMNS)
        for row in all_rows:
            writer.writerow(row)
    print("Saved", len(all_rows), "rows to", file_path)
    return file_path


def main():
    city = get_city()
    seeds = config.TRAIN_SEEDS + [config.TEST_SEED]
    for seed in seeds:
        print("Recording simulator run with seed", seed)
        record_one_run(city, seed)


if __name__ == "__main__":
    main()
