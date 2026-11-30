"""
Calibration: makes the whole-route ranges honest.

The problem (found in week 2): adding up road ranges along a route gives
ranges that are wrong far ahead -- too wide, and the middle guess too fast.

The fix, in plain words:
  1. On a separate simulator run, collect many (prediction, real time) pairs.
  2. For each one, measure the miss in units of the predicted range width:
         score = (real time - middle guess) / (range width)
     e.g. score 0.5 = "half a range-width slower than the middle guess".
  3. Group the scores by how far ahead the prediction was, and sort them.
  4. To make a range that is right X% of the time, take the scores at the
     matching percentiles (e.g. 5th and 95th for 90%) and turn them back
     into seconds:  low = middle + score_low * width,  high = middle + score_high * width

This is called "conformal calibration". It is simple, and it works for
any confidence level we choose (80%, 90%, 95% ...), which is exactly what
the green windows need.

Run:  python -m ml.calibrate
"""

import json
import os

import config
from city.load_map import get_city
from ml.route_guesses import collect

# Groups by the PREDICTED time ahead (we don't know the real one yet).
GROUP_EDGES = [0, 60, 120, 240, 480]


def group_of(predicted_mid):
    group = 0
    for index in range(len(GROUP_EDGES)):
        if predicted_mid >= GROUP_EDGES[index]:
            group = index
    return group


def range_width(guess):
    width = guess["add_high"] - guess["add_low"]
    if width < 1:
        width = 1
    return width


# The value a given share of the way through a sorted list (0.0 to 1.0).
def percentile(sorted_numbers, share):
    position = int(share * (len(sorted_numbers) - 1))
    return sorted_numbers[position]


class Calibrator:
    def __init__(self, scores_by_group):
        self.scores_by_group = scores_by_group   # list of sorted lists

    # Calibrated (low, high) seconds for one route prediction.
    def calibrated_range(self, guess, confidence):
        group = group_of(guess["mid"])
        # If no examples were seen this far ahead, use the nearest closer group.
        while len(self.scores_by_group[group]) == 0 and group > 0:
            group = group - 1
        scores = self.scores_by_group[group]
        miss_share = (1 - confidence) / 2
        score_low = percentile(scores, miss_share)
        score_high = percentile(scores, 1 - miss_share)
        width = range_width(guess)
        low = guess["mid"] + score_low * width
        high = guess["mid"] + score_high * width
        if low < 0:
            low = 0
        return low, high


def build_calibrator(pairs):
    scores_by_group = []
    for index in range(len(GROUP_EDGES)):
        scores_by_group.append([])

    for guess, real in pairs:
        score = (real - guess["mid"]) / range_width(guess)
        scores_by_group[group_of(guess["mid"])].append(score)

    for scores in scores_by_group:
        scores.sort()
    return Calibrator(scores_by_group)


def calibrator_path(graph):
    return os.path.join(config.MODEL_FOLDER, graph.name, "calibration.json")


def save_calibrator(calibrator, graph):
    with open(calibrator_path(graph), "w") as f:
        json.dump({"group_edges": GROUP_EDGES, "scores": calibrator.scores_by_group}, f)


def load_calibrator(graph):
    with open(calibrator_path(graph)) as f:
        data = json.load(f)
    return Calibrator(data["scores"])


def main():
    city = get_city()
    print("Collecting route predictions on calibration run (seed %d)..." % config.CALIBRATION_SEED)
    pairs = collect(city, config.CALIBRATION_SEED)
    calibrator = build_calibrator(pairs)
    save_calibrator(calibrator, city)

    print("Saved", calibrator_path(city))
    print("Scores per group (how far ahead -> count, 10th / 50th / 90th score):")
    for index in range(len(GROUP_EDGES)):
        scores = calibrator.scores_by_group[index]
        if len(scores) == 0:
            continue
        print("  %4d s+ -> %6d, %5.2f / %5.2f / %5.2f"
              % (GROUP_EDGES[index], len(scores), percentile(scores, 0.1),
                 percentile(scores, 0.5), percentile(scores, 0.9)))


if __name__ == "__main__":
    main()
