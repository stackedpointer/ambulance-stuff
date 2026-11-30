"""
Who goes where.

  CallQueue                  waiting emergencies, most urgent first (a heap)
  closest_free_ambulance()   ONE backwards Dijkstra from the scene finds the
                             free ambulance that can get there fastest
  choose_hospital()          A* to each hospital that can treat this case;
                             pick the lowest drive time + waiting time
"""

import heapq

from search.astar import astar
from search.dijkstra import dijkstra


class CallQueue:
    def __init__(self):
        self.heap = []

    # Ordered by (priority, call time): urgent first, then whoever called first.
    def add(self, emergency):
        heapq.heappush(self.heap, (emergency.priority, emergency.call_time, emergency.number, emergency))

    def peek(self):
        return self.heap[0][3]

    def pop(self):
        return heapq.heappop(self.heap)[3]

    def __len__(self):
        return len(self.heap)


# Searching BACKWARDS from the scene gives, for every junction, the driving
# time from that junction to the scene. So one search covers every ambulance.
# Returns (ambulance, seconds, path from ambulance to scene), or None.
def closest_free_ambulance(city, scene, free_ambulances):
    if len(free_ambulances) == 0:
        return None
    result = dijkstra(city, scene, backwards=True)

    best = None
    for ambulance in free_ambulances:
        if ambulance.node in result.best_time:
            if best is None or result.best_time[ambulance.node] < result.best_time[best.node]:
                best = ambulance
    if best is None:
        return None

    # Backwards parent links point towards the scene, so following them
    # from the ambulance gives the forward route.
    path = [best.node]
    while path[-1] != scene:
        path.append(result.parent[path[-1]])
    return best, result.best_time[best.node], path


# Returns (best hospital, its path, list of (hospital, drive s, wait s) for every option).
def choose_hospital(city, scene, kind, hospitals):
    options = []
    best = None
    best_total = None
    best_path = None
    for hospital in hospitals:
        if kind not in hospital.treats:
            continue
        drive, path, work = astar(city, scene, hospital.node)
        if drive is None:
            continue
        wait = hospital.wait_minutes * 60
        options.append((hospital, drive, wait))
        if best is None or drive + wait < best_total:
            best = hospital
            best_total = drive + wait
            best_path = path
    return best, best_path, options
