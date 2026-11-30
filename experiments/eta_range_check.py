"""
Live check of whole-route arrival ranges (run AFTER ml.calibrate).

On a new simulator run (CHECK_SEED), we predict routes for real cars and
see how often the real time lands inside the range, for:
  - "add up":     adding up road ranges (too wide far ahead)
  - "sqrt rule":  square-root rule (too narrow far ahead)
  - "calibrated": our calibration step, at 80% and 90% confidence

Grouped by how far ahead the prediction was.

Run:  python -m experiments.eta_range_check
"""

import os

import config
from city.load_map import get_city
from ml.calibrate import GROUP_EDGES, group_of, load_calibrator
from ml.route_guesses import collect


def summarise(pairs, calibrator, city):
    lines = []
    lines.append("Live route check on simulator run %d (%s), %d answers"
                 % (config.CHECK_SEED, city.name, len(pairs)))
    lines.append("Each cell: % of real times inside the range / average range width")
    lines.append("")
    lines.append("ahead   |  count | middle err |  add up (80%)  |  sqrt (80%)    | calibrated 80% | calibrated 90%")

    for group in range(len(GROUP_EDGES)):
        count = 0
        error_total = 0.0
        inside = {"add": 0, "sqrt": 0, "c80": 0, "c90": 0}
        width = {"add": 0.0, "sqrt": 0.0, "c80": 0.0, "c90": 0.0}

        for guess, real in pairs:
            if group_of(guess["mid"]) != group:
                continue
            count = count + 1
            error_total = error_total + abs(real - guess["mid"])

            ranges = {
                "add": (guess["add_low"], guess["add_high"]),
                "sqrt": (guess["sqrt_low"], guess["sqrt_high"]),
                "c80": calibrator.calibrated_range(guess, 0.8),
                "c90": calibrator.calibrated_range(guess, 0.9),
            }
            for name in ranges:
                low, high = ranges[name]
                if low <= real <= high:
                    inside[name] = inside[name] + 1
                width[name] = width[name] + (high - low)

        if count == 0:
            continue
        label = "%d s+" % GROUP_EDGES[group]
        cells = []
        for name in ["add", "sqrt", "c80", "c90"]:
            cells.append("%5.1f%% / %5.1f s" % (100 * inside[name] / count, width[name] / count))
        lines.append("%-7s | %6d | %8.1f s | %s" % (label, count, error_total / count, " | ".join(cells)))
    return "\n".join(lines)


def main():
    city = get_city()
    pairs = collect(city, config.CHECK_SEED)
    calibrator = load_calibrator(city)
    text = summarise(pairs, calibrator, city)
    print()
    print(text)
    os.makedirs(config.RESULTS_FOLDER, exist_ok=True)
    file_path = os.path.join(config.RESULTS_FOLDER, "eta_range_check_" + city.name + ".txt")
    with open(file_path, "w") as f:
        f.write(text + "\n")
    print("Saved:", file_path)


if __name__ == "__main__":
    main()
