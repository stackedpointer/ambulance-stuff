"""
Experiment E1 (+E2 +E5): does the green corridor work, and what does it cost?

For each simulator run (CORRIDOR_SEEDS) we send the SAME ambulance trips
(one every 5 minutes) under each setting:

  none      no help
  fixed     fixed margins around the middle guess (what most systems do)
  ours 80%  green window from the calibrated 80% range
  ours 90%  ... 90% range
  ours 95%  ... 95% range

We measure:
  - ambulance trip time
  - seconds the ambulance sat waiting at red lights (what we want near 0)
  - total seconds lights were held green
  - extra delay for everyone else, compared with "none"
    (SUMO's delay for every normal car, added up, per ambulance trip)

The headline chart puts "waiting at lights" against "cost to others":
fixed margins are one point, our method is a curve you can move along
by choosing how sure to be.

Run:  python -m experiments.e1_corridor
"""

import multiprocessing
import os

import config
from city.load_map import get_city
from simulation.corridor_run import CorridorRun

SETTINGS = [
    ("none", "none", 0),
    ("fixed", "fixed", 0),
    ("ours 80%", "ours", 0.8),
    ("ours 90%", "ours", 0.9),
    ("ours 95%", "ours", 0.95),
]


def average(numbers):
    if len(numbers) == 0:
        return 0
    return sum(numbers) / len(numbers)


PARALLEL_RUNS = 4   # simulations at the same time (one per CPU core)


# Runs one (setting, seed) simulation. Used by the worker processes.
def run_one(job):
    label, mode, confidence, seed = job
    city = get_city()
    print("Running %-9s seed %d ..." % (label, seed), flush=True)
    return CorridorRun(city, seed, mode, confidence).run()


def run_all(city):
    jobs = []
    for label, mode, confidence in SETTINGS:
        for seed in config.CORRIDOR_SEEDS:
            jobs.append((label, mode, confidence, seed))

    # Each simulation is independent, so run several at once.
    with multiprocessing.Pool(PARALLEL_RUNS) as pool:
        outputs = pool.map(run_one, jobs)

    # results[label] = list of run results, one per seed, in seed order
    results = {}
    for index in range(len(jobs)):
        label = jobs[index][0]
        if label not in results:
            results[label] = []
        results[label].append(outputs[index])
    return results


# Extra delay for normal cars compared with "none", per ambulance trip.
def extra_delay_per_ambulance(run_result, none_result):
    extra = 0.0
    for car in run_result["car_delays"]:
        if car in none_result["car_delays"]:
            extra = extra + run_result["car_delays"][car] - none_result["car_delays"][car]
    return extra / len(run_result["ambulances"])


def summarise(results):
    rows = []
    for label, mode, confidence in SETTINGS:
        trip_times = []
        light_waits = []
        light_stops = []
        held = []
        extra = []
        for seed_index in range(len(config.CORRIDOR_SEEDS)):
            run_result = results[label][seed_index]
            none_result = results["none"][seed_index]
            for ambulance in run_result["ambulances"]:
                trip_times.append(ambulance.trip_time)
                light_waits.append(ambulance.light_wait_seconds)
                light_stops.append(ambulance.light_stops)
            held.append(run_result["held_seconds"] / len(run_result["ambulances"]))
            extra.append(extra_delay_per_ambulance(run_result, none_result))

        rows.append({
            "setting": label,
            "ambulance_trips": len(trip_times),
            "trip_time_s": average(trip_times),
            "light_wait_s": average(light_waits),
            "light_stops": average(light_stops),
            "green_held_s_per_trip": average(held),
            "extra_delay_others_s_per_trip": average(extra),
        })
    return rows


def save(rows, city):
    os.makedirs(config.RESULTS_FOLDER, exist_ok=True)
    lines = []
    lines.append("E1: green corridor on %s, runs %s, ambulance every %d s"
                 % (city.name, config.CORRIDOR_SEEDS, config.AMBULANCE_EVERY_SECONDS))
    lines.append("")
    lines.append("setting   | trips | trip time | waiting at lights | stops at lights | green held / trip | extra delay to others / trip")
    for row in rows:
        lines.append("%-9s | %5d | %7.1f s | %15.1f s | %15.2f | %15.1f s | %18.0f car-s"
                     % (row["setting"], row["ambulance_trips"], row["trip_time_s"],
                        row["light_wait_s"], row["light_stops"],
                        row["green_held_s_per_trip"], row["extra_delay_others_s_per_trip"]))
    text = "\n".join(lines)
    print()
    print(text)
    with open(os.path.join(config.RESULTS_FOLDER, "e1_corridor_" + city.name + ".txt"), "w") as f:
        f.write(text + "\n")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    figure, axis = plt.subplots(figsize=(6.5, 4.5))
    ours_x = []
    ours_y = []
    for row in rows:
        x = row["extra_delay_others_s_per_trip"]
        y = row["light_wait_s"]
        if row["setting"].startswith("ours"):
            ours_x.append(x)
            ours_y.append(y)
            axis.scatter([x], [y], color="tab:blue")
        else:
            axis.scatter([x], [y], color="tab:gray", marker="s")
        axis.annotate(row["setting"], (x, y), textcoords="offset points", xytext=(6, 4))
    axis.plot(ours_x, ours_y, color="tab:blue")
    axis.set_xlabel("Extra delay to other drivers per ambulance trip (car-seconds)")
    axis.set_ylabel("Ambulance waiting at red lights (s per trip)")
    axis.set_title("Green corridor trade-off (%s)" % city.name)
    figure.tight_layout()
    chart = os.path.join(config.RESULTS_FOLDER, "e1_corridor_" + city.name + ".png")
    figure.savefig(chart, dpi=120)
    print("Saved:", chart)


def main():
    city = get_city()
    results = run_all(city)
    rows = summarise(results)
    save(rows, city)


if __name__ == "__main__":
    main()
