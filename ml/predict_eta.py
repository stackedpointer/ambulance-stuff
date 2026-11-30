"""
Uses the trained models to predict arrival-time ranges.

  predict_road(...)   -> (low, mid, high) seconds for ONE road
  predict_route(...)  -> for EACH road on a route, the range of the
                         total time from now until the end of that road

Adding up ranges along a route
------------------------------
Each road has its own range. To get a range for the whole trip so far:
  - the middle guess is easy: add up the middle guesses.
  - the width is trickier. Simply adding the widths assumes every road
    is slow at once, which is rare, so the range comes out too wide.
    The "square-root rule" assumes roads are slow or fast independently:
        width = sqrt(width1^2 + width2^2 + ...)
    which is narrower. We compute both and let the live check
    (experiments/eta_range_check.py) show which one is honest.
"""

import math
import os

import lightgbm

import config
from ml.features import make_feature_row


class EtaModel:
    def __init__(self, graph):
        folder = os.path.join(config.MODEL_FOLDER, graph.name)
        self.low_model = lightgbm.Booster(model_file=os.path.join(folder, "eta_low.txt"))
        self.mid_model = lightgbm.Booster(model_file=os.path.join(folder, "eta_mid.txt"))
        self.high_model = lightgbm.Booster(model_file=os.path.join(folder, "eta_high.txt"))

    # Range of seconds for one road. Returns (low, mid, high).
    def predict_road(self, road, ends_at_signal, snapshot_entry, lookahead_s, arrival_second):
        row = make_feature_row(road, ends_at_signal, snapshot_entry, lookahead_s, arrival_second)
        low = self.low_model.predict([row])[0]
        mid = self.mid_model.predict([row])[0]
        high = self.high_model.predict([row])[0]
        three = sorted([low, mid, high])
        return three[0], three[1], three[2]

    # roads: list of (road, ends_at_signal, snapshot_entry) in driving order.
    # now: current simulation second.
    # first_fraction: how much of the FIRST road is still left (1.0 = all of it),
    # for an ambulance that is part-way along its current road.
    # Returns one dict per road with the range of "seconds from now until
    # the end of this road", using both ways of adding up widths.
    def predict_route(self, roads, now, first_fraction=1.0):
        results = []
        total_mid = 0.0
        sum_low_widths = 0.0      # for the "add up" way
        sum_high_widths = 0.0
        sum_low_squares = 0.0     # for the "square-root" way
        sum_high_squares = 0.0

        for road, ends_at_signal, snapshot_entry in roads:
            # We expect to reach this road after total_mid seconds,
            # so that is how far ahead this prediction is.
            lookahead = total_mid
            low, mid, high = self.predict_road(road, ends_at_signal, snapshot_entry,
                                               lookahead, now + lookahead)
            if len(results) == 0:
                low = low * first_fraction
                mid = mid * first_fraction
                high = high * first_fraction
            total_mid = total_mid + mid
            sum_low_widths = sum_low_widths + (mid - low)
            sum_high_widths = sum_high_widths + (high - mid)
            sum_low_squares = sum_low_squares + (mid - low) ** 2
            sum_high_squares = sum_high_squares + (high - mid) ** 2

            results.append({
                "mid": total_mid,
                "add_low": total_mid - sum_low_widths,
                "add_high": total_mid + sum_high_widths,
                "sqrt_low": total_mid - math.sqrt(sum_low_squares),
                "sqrt_high": total_mid + math.sqrt(sum_high_squares),
            })
        return results
