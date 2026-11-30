"""
Uses the trained models to predict arrival-time ranges.

  predict_route(...)  -> for EACH road on a route, the range of the
                         total time from now until the end of that road

Why two passes (speed)
----------------------
Each road's prediction needs to know how far ahead it is (lookahead),
which depends on the roads before it. Asking the model one road at a time
is slow on a big map (100+ road pieces per route, every 5 seconds).
So we do it in two passes, each asking about ALL roads at once:
  pass 1: rough lookahead from empty-road times -> middle guesses
  pass 2: lookahead from the pass-1 middle guesses -> low / mid / high

Adding up ranges along a route
------------------------------
  - the middle guess: add up the middle guesses.
  - the width: simply adding widths assumes every road is slow at once
    (too wide); the "square-root rule" assumes roads are independent
    (too narrow). We give both; ml/calibrate.py then fixes the range.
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

    # Feature rows for every road, given how far ahead each one is.
    def make_rows(self, roads, now, lookaheads):
        rows = []
        for index in range(len(roads)):
            road, ends_at_signal, snapshot_entry = roads[index]
            lookahead = lookaheads[index]
            rows.append(make_feature_row(road, ends_at_signal, snapshot_entry,
                                         lookahead, now + lookahead))
        return rows

    # How far ahead each road starts, if road i takes times[i] seconds.
    def start_times(self, times, first_fraction):
        starts = []
        total = 0.0
        for index in range(len(times)):
            starts.append(total)
            if index == 0:
                total = total + times[index] * first_fraction
            else:
                total = total + times[index]
        return starts

    # roads: list of (road, ends_at_signal, snapshot_entry) in driving order.
    # now: current simulation second.
    # first_fraction: how much of the FIRST road is still left (1.0 = all of it),
    # for an ambulance that is part-way along its current road.
    # Returns one dict per road with the range of "seconds from now until
    # the end of this road", using both ways of adding up widths.
    def predict_route(self, roads, now, first_fraction=1.0):
        if len(roads) == 0:
            return []

        # Pass 1: rough lookaheads from empty-road times.
        free_flow = []
        for road, ends_at_signal, snapshot_entry in roads:
            free_flow.append(road.length_m / (road.speed_kmh / 3.6))
        rough_starts = self.start_times(free_flow, first_fraction)
        rough_mids = self.mid_model.predict(self.make_rows(roads, now, rough_starts))

        # Pass 2: better lookaheads from the pass-1 middle guesses.
        starts = self.start_times(list(rough_mids), first_fraction)
        rows = self.make_rows(roads, now, starts)
        lows = self.low_model.predict(rows)
        mids = self.mid_model.predict(rows)
        highs = self.high_model.predict(rows)

        results = []
        total_mid = 0.0
        sum_low_widths = 0.0      # for the "add up" way
        sum_high_widths = 0.0
        sum_low_squares = 0.0     # for the "square-root" way
        sum_high_squares = 0.0
        for index in range(len(roads)):
            low, mid, high = sorted([lows[index], mids[index], highs[index]])
            if index == 0:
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
