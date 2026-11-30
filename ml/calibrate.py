"""
Calibration: makes the whole-route ranges honest.

Problem: adding up road ranges along a route gives a range that is too
wide far ahead (roads are not all slow at the same time).

Fix ("conformal calibration"), in plain words:
  1. On a separate simulator run, collect many (prediction, real time) pairs.
  2. Measure each miss in units of the raw range width:
         score = (real time - middle guess) / (raw range width)
     e.g. 0.5 = "half a range-width slower than the middle guess".
  3. Group the scores by how far ahead the prediction was, and sort them.
  4. For a range that is right X% of the time, take the scores at the
     matching percentiles (5th and 95th for 90%) and turn them back into
     seconds:  low = middle + score_low * width,  high = middle + score_high * width

Run:  python -m ml.calibrate   (setup_model.py does this for you)
"""

import json
import os

import config
from city.load_map import get_city
from ml.route_guesses import collect

GROUP_EDGES = [0, 60, 120, 240, 480]   # seconds ahead (predicted)


def group_of(predicted_mid):
    group = 0
    for index in range(len(GROUP_EDGES)):
        if predicted_mid >= GROUP_EDGES[index]:
            group = index
    return group


def range_width(guess):
    return max(guess["high"] - guess["low"], 1)


# The value a given share of the way through a sorted list (0.0 to 1.0).
def percentile(sorted_numbers, share):
    return sorted_numbers[int(share * (len(sorted_numbers) - 1))]


class Calibrator:
    def __init__(self, scores_by_group):
        self.scores_by_group = scores_by_group   # one sorted list per group

    # Calibrated (low, high) seconds for one route prediction.
    def calibrated_range(self, guess, confidence):
        group = group_of(guess["mid"])
        while len(self.scores_by_group[group]) == 0 and group > 0:
            group = group - 1   # no examples this far ahead: use the next closer group
        scores = self.scores_by_group[group]
        miss_share = (1 - confidence) / 2
        width = range_width(guess)
        low = guess["mid"] + percentile(scores, miss_share) * width
        high = guess["mid"] + percentile(scores, 1 - miss_share) * width
        return max(low, 0), high


def build_calibrator(pairs):
    scores_by_group = []
    for index in range(len(GROUP_EDGES)):
        scores_by_group.append([])
    for guess, real in pairs:
        scores_by_group[group_of(guess["mid"])].append((real - guess["mid"]) / range_width(guess))
    for scores in scores_by_group:
        scores.sort()
    return Calibrator(scores_by_group)


def calibrator_path(graph):
    return os.path.join(config.MODEL_FOLDER, graph.name, "calibration.json")


def load_calibrator(graph):
    with open(calibrator_path(graph)) as f:
        return Calibrator(json.load(f)["scores"])


def main():
    city = get_city()
    print("Collecting route predictions on calibration run (seed %d)..." % config.CALIBRATION_SEED)
    calibrator = build_calibrator(collect(city, config.CALIBRATION_SEED))
    with open(calibrator_path(city), "w") as f:
        json.dump({"group_edges": GROUP_EDGES, "scores": calibrator.scores_by_group}, f)
    print("Saved", calibrator_path(city))
    for index in range(len(GROUP_EDGES)):
        print("  predictions %d s+ ahead: %d examples" % (GROUP_EDGES[index], len(calibrator.scores_by_group[index])))


if __name__ == "__main__":
    main()
