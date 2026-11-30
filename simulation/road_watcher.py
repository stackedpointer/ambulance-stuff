"""
RoadWatcher: every few seconds, writes down what every road looks like
(cars on it, their average speed, how many are stopped).

It keeps only the recent snapshots (enough for the longest lookahead),
so memory stays small even on a big map.
"""

import libsumo as sumo

import config


class RoadWatcher:
    def __init__(self, edge_ids):
        self.edge_ids = edge_ids
        self.snapshots = {}   # snapshot time -> {edge id: (cars, mean speed m/s, stopped)}
        self.keep_seconds = max(config.LOOKAHEADS_SECONDS) + 900

    # Call once per simulation step.
    def update(self, now):
        if now % config.SNAPSHOT_EVERY_SECONDS != 0:
            return

        snapshot = {}
        for edge in self.edge_ids:
            cars = sumo.edge.getLastStepVehicleNumber(edge)
            speed = sumo.edge.getLastStepMeanSpeed(edge)
            stopped = sumo.edge.getLastStepHaltingNumber(edge)
            snapshot[edge] = (cars, speed, stopped)
        self.snapshots[now] = snapshot

        # Forget snapshots that are too old to ever be needed.
        too_old = []
        for snapshot_time in self.snapshots:
            if snapshot_time < now - self.keep_seconds:
                too_old.append(snapshot_time)
        for snapshot_time in too_old:
            del self.snapshots[snapshot_time]

    # The most recent snapshot taken at or before this time, or None.
    def snapshot_at(self, when):
        every = config.SNAPSHOT_EVERY_SECONDS
        snapshot_time = int(when // every) * every
        if snapshot_time in self.snapshots:
            return self.snapshots[snapshot_time]
        return None

    def latest(self):
        if len(self.snapshots) == 0:
            return None
        return self.snapshots[max(self.snapshots.keys())]
