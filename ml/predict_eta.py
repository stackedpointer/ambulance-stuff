"""
Uses the trained models to predict arrival-time ranges along a route.

predict_route() returns, for EACH road, the time from now until the end
of that road: a middle guess plus a raw low-high range (the road ranges
added up). The raw range is too wide far ahead, so ml/calibrate.py turns
it into an honest one.

Two passes, for speed: each road's prediction needs to know how far ahead
it is, which depends on the roads before it. Asking the model one road at
a time is slow on a big map, so we ask about all roads at once, twice:
  pass 1: rough lookahead from empty-road times -> middle guesses
  pass 2: lookahead from the pass-1 middle guesses -> low / mid / high
"""

import os

import lightgbm

import config
from ml.features import make_feature_row


# Seconds from now until each road starts, if road i takes times[i] seconds.
# Only first_fraction of the first road is still ahead of the ambulance.
def start_times(times, first_fraction):
    starts = []
    total = 0.0
    for index in range(len(times)):
        starts.append(total)
        share = first_fraction if index == 0 else 1
        total = total + times[index] * share
    return starts


class EtaModel:
    def __init__(self, graph):
        folder = os.path.join(config.MODEL_FOLDER, graph.name)
        self.low_model = lightgbm.Booster(model_file=os.path.join(folder, "eta_low.txt"))
        self.mid_model = lightgbm.Booster(model_file=os.path.join(folder, "eta_mid.txt"))
        self.high_model = lightgbm.Booster(model_file=os.path.join(folder, "eta_high.txt"))

    # One feature row per road, given how far ahead each one starts.
    def make_rows(self, roads, now, lookaheads):
        rows = []
        for index in range(len(roads)):
            road, ends_at_signal, snapshot_entry = roads[index]
            rows.append(make_feature_row(road, ends_at_signal, snapshot_entry,
                                         lookaheads[index], now + lookaheads[index]))
        return rows

    # roads: list of (road, ends_at_signal, snapshot_entry) in driving order.
    # first_fraction: share of the first road still ahead (1.0 = all of it).
    # Returns one dict per road: {"mid", "low", "high"} seconds until its end.
    def predict_route(self, roads, now, first_fraction=1.0):
        if len(roads) == 0:
            return []

        empty_road_times = []
        for road, ends_at_signal, snapshot_entry in roads:
            empty_road_times.append(road.length_m / (road.speed_kmh / 3.6))
        rough_mids = self.mid_model.predict(self.make_rows(roads, now, start_times(empty_road_times, first_fraction)))

        rows = self.make_rows(roads, now, start_times(list(rough_mids), first_fraction))
        lows = self.low_model.predict(rows)
        mids = self.mid_model.predict(rows)
        highs = self.high_model.predict(rows)

        results = []
        total_mid = 0.0
        total_below = 0.0    # how far below the middle the range reaches
        total_above = 0.0    # how far above
        for index in range(len(roads)):
            low, mid, high = sorted([lows[index], mids[index], highs[index]])
            share = first_fraction if index == 0 else 1
            total_mid = total_mid + mid * share
            total_below = total_below + (mid - low) * share
            total_above = total_above + (high - mid) * share
            results.append({"mid": total_mid, "low": total_mid - total_below, "high": total_mid + total_above})
        return results
