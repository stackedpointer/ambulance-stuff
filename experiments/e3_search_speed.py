"""
Experiment E3: does A* actually help on a real city map?

For many random (start, goal) pairs we run Dijkstra and A* and record:
  - did they give the same travel time? (they must)
  - how many intersections each one looked at
  - how long each one took

Saves a CSV and a bar chart in experiments/results/.

Run:  python -m experiments.e3_search_speed
"""

import csv
import os
import random
import time

import config
from city.load_map import get_city
from search.astar import astar
from search.dijkstra import fastest_route


def average(numbers):
    if len(numbers) == 0:
        return 0
    return sum(numbers) / len(numbers)


def run():
    city = get_city()
    rng = random.Random(config.RANDOM_SEED)
    nodes = city.all_node_ids()

    rows = []
    for pair_number in range(config.NUMBER_OF_TEST_PAIRS):
        start = rng.choice(nodes)
        goal = rng.choice(nodes)

        clock = time.perf_counter()
        d_time, _, d_work = fastest_route(city, start, goal)
        d_ms = (time.perf_counter() - clock) * 1000

        clock = time.perf_counter()
        a_time, _, a_work = astar(city, start, goal)
        a_ms = (time.perf_counter() - clock) * 1000

        rows.append({
            "pair": pair_number,
            "travel_time_s": round(d_time, 2),
            "same_answer": abs(d_time - a_time) < 1e-6,
            "dijkstra_nodes": d_work,
            "astar_nodes": a_work,
            "dijkstra_ms": round(d_ms, 3),
            "astar_ms": round(a_ms, 3),
        })
    return city, rows


def summarise(city, rows):
    same = 0
    d_nodes = []
    a_nodes = []
    d_ms = []
    a_ms = []
    for row in rows:
        if row["same_answer"]:
            same = same + 1
        d_nodes.append(row["dijkstra_nodes"])
        a_nodes.append(row["astar_nodes"])
        d_ms.append(row["dijkstra_ms"])
        a_ms.append(row["astar_ms"])

    summary = {
        "intersections": city.node_count(),
        "roads": city.road_count(),
        "pairs": len(rows),
        "same_answer": same,
        "dijkstra_nodes_mean": average(d_nodes),
        "astar_nodes_mean": average(a_nodes),
        "dijkstra_ms_mean": average(d_ms),
        "astar_ms_mean": average(a_ms),
    }
    return summary


def save(rows, summary):
    os.makedirs(config.RESULTS_FOLDER, exist_ok=True)

    csv_path = os.path.join(config.RESULTS_FOLDER, "e3_search_speed.csv")
    with open(csv_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        for row in rows:
            writer.writerow(row)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    figure, (left, right) = plt.subplots(1, 2, figsize=(9, 4))
    left.bar(["Dijkstra", "A*"], [summary["dijkstra_nodes_mean"], summary["astar_nodes_mean"]])
    left.set_title("Intersections looked at (mean)")
    right.bar(["Dijkstra", "A*"], [summary["dijkstra_ms_mean"], summary["astar_ms_mean"]])
    right.set_title("Time per search (ms, mean)")
    figure.suptitle("E3: %d random pairs on the Noida map" % summary["pairs"])
    figure.tight_layout()
    chart_path = os.path.join(config.RESULTS_FOLDER, "e3_search_speed.png")
    figure.savefig(chart_path, dpi=120)
    return csv_path, chart_path


def main():
    city, rows = run()
    summary = summarise(city, rows)
    csv_path, chart_path = save(rows, summary)

    print("Map:", summary["intersections"], "intersections,", summary["roads"], "roads")
    print("Same answer on", summary["same_answer"], "of", summary["pairs"], "pairs")
    print("Mean intersections looked at: Dijkstra %.1f, A* %.1f"
          % (summary["dijkstra_nodes_mean"], summary["astar_nodes_mean"]))
    saved = 100 * (1 - summary["astar_nodes_mean"] / summary["dijkstra_nodes_mean"])
    print("A* looked at %.1f%% fewer intersections" % saved)
    print("Mean time: Dijkstra %.2f ms, A* %.2f ms"
          % (summary["dijkstra_ms_mean"], summary["astar_ms_mean"]))
    print("Saved:", csv_path)
    print("Saved:", chart_path)


if __name__ == "__main__":
    main()
