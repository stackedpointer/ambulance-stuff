"""
Records training data for the arrival-time model.

We run the traffic simulator and watch every car. Each time a car moves
from one road onto the next, we know how long the road took.
That becomes training rows: "this road, in these conditions, took X s".

For one trip along one road we make several rows, one per lookahead
(0 s, 60 s, 120 s ...). The lookahead row uses the snapshot taken that
many seconds BEFORE the car entered the road. This teaches the model
how much less certain it should be when predicting further ahead.

Run:  python -m ml.make_dataset
"""

import csv
import multiprocessing
import os

import libsumo as sumo

import config
from city.load_map import get_city
from ml.features import FEATURE_NAMES, make_feature_row, ambulance_style_time
from simulation.car_watcher import CarWatcher
from simulation.make_traffic import write_trips
from simulation.road_watcher import RoadWatcher
from simulation.sumo_network import build_network, edge_lookup, find_signal_nodes
from simulation.sumo_runner import start_simulation, stop_simulation

EXTRA_COLUMNS = ["target_s", "time_on_road_s", "edge", "car", "enter_second", "seed"]


def dataset_path(graph, seed):
    folder = os.path.join(config.TRAINING_FOLDER, graph.name)
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "roads_seed%d.csv" % seed)


# One training row per lookahead for one finished road.
def rows_for(finished, road, ends_at_signal, road_watcher, seed):
    target = ambulance_style_time(finished.time_on_road, finished.stopped_seconds, ends_at_signal)
    rows = []
    for lookahead in config.LOOKAHEADS_SECONDS:
        snapshot = road_watcher.snapshot_at(finished.entered_at - lookahead)
        if snapshot is None:
            continue  # too early in the simulation for this lookahead
        features = make_feature_row(road, ends_at_signal, snapshot[finished.edge],
                                    lookahead, finished.entered_at)
        rows.append(features + [target, finished.time_on_road, finished.edge,
                                finished.car, finished.entered_at, seed])
    return rows


def record_one_run(graph, seed):
    net_file = build_network(graph)
    trips_file = write_trips(graph, seed)
    roads = edge_lookup(graph)
    signal_nodes = find_signal_nodes(graph)
    road_watcher = RoadWatcher(list(roads.keys()))
    car_watcher = CarWatcher()
    all_rows = []

    start_simulation(net_file, trips_file, seed)
    for step in range(config.SIM_SECONDS):
        sumo.simulationStep()
        now = sumo.simulation.getTime()
        road_watcher.update(now)

        for finished in car_watcher.update(now):
            road = roads[finished.edge]
            ends_at_signal = road.to_id in signal_nodes
            all_rows.extend(rows_for(finished, road, ends_at_signal, road_watcher, seed))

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


def record_seed(seed):
    print("Recording simulator run with seed", seed, flush=True)
    return record_one_run(get_city(), seed)


def main():
    seeds = config.TRAIN_SEEDS + [config.TEST_SEED]
    build_network(get_city())   # build once, before the runs start together
    # The runs are independent, so record them at the same time.
    with multiprocessing.Pool(len(seeds)) as pool:
        pool.map(record_seed, seeds)


if __name__ == "__main__":
    main()
