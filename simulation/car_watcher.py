"""
CarWatcher: watches every car in the simulator, one step at a time,
and reports each time a car finishes a road.

For each finished road it tells us:
  - which car, which road, which road it moved onto
  - when it entered the road and how long it took
  - how many seconds it spent stopped on that road

Used by the dataset recorder and the route-range checks, so the
"watch every car" logic is written only once.
"""

import libsumo as sumo

from simulation.sumo_runner import is_normal_road

STOPPED_SPEED = 0.1   # m/s; slower than this counts as stopped


class FinishedRoad:
    def __init__(self, car, edge, next_edge, entered_at, time_on_road, stopped_seconds):
        self.car = car
        self.edge = edge
        self.next_edge = next_edge
        self.entered_at = entered_at
        self.time_on_road = time_on_road
        self.stopped_seconds = stopped_seconds


class CarWatcher:
    def __init__(self):
        self.current_road = {}   # car -> road it is on now
        self.entered_at = {}     # car -> second it entered (None = don't trust this road)
        self.stopped = {}        # car -> seconds stopped on this road so far

    # Call once per simulation step. Returns a list of FinishedRoad.
    def update(self, now):
        finished = []

        # A "teleported" car (stuck too long) gives a fake time, so drop its road.
        for car in sumo.simulation.getStartingTeleportIDList():
            self.entered_at[car] = None

        for car in sumo.vehicle.getIDList():
            edge = sumo.vehicle.getRoadID(car)
            speed = sumo.vehicle.getSpeed(car)

            if car not in self.current_road:
                if is_normal_road(edge):
                    # First road: the car started part-way along it, so skip it.
                    self.current_road[car] = edge
                    self.entered_at[car] = None
                    self.stopped[car] = 0
                continue

            # Still on the same road, or crossing a junction (counts as the same road).
            if not is_normal_road(edge) or edge == self.current_road[car]:
                if speed < STOPPED_SPEED:
                    self.stopped[car] = self.stopped[car] + 1
                continue

            # The car has just moved onto a new road.
            old_edge = self.current_road[car]
            if self.entered_at[car] is not None:
                finished.append(FinishedRoad(
                    car, old_edge, edge, self.entered_at[car],
                    now - self.entered_at[car], self.stopped[car],
                ))
            self.current_road[car] = edge
            self.entered_at[car] = now
            self.stopped[car] = 0

        return finished
