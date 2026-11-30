"""
A* search: Dijkstra plus a guess of the remaining time.

The guess (heuristic) = straight-line distance / fastest speed in the city.

Why the guess is safe (admissible): no real road is shorter than a
straight line, and no car goes faster than the fastest road allows.
Congestion only makes things slower. So the guess never overestimates,
and A* returns exactly the same travel time as Dijkstra -- it just
looks at fewer intersections because it heads toward the goal.
"""

import heapq

from city.geo import distance_meters
from search.dijkstra import build_path


# Lowest possible time (seconds) to get from node to goal.
def guess_time_left(graph, node, goal, fastest_m_per_s):
    a = graph.intersections[node]
    b = graph.intersections[goal]
    meters = distance_meters(a.lat, a.lon, b.lat, b.lon)
    return meters / fastest_m_per_s


# Fastest route from start to goal.
# Returns (travel time, path, nodes expanded).
def astar(graph, start, goal):
    fastest_m_per_s = graph.max_speed_kmh() / 3.6

    best_time = {start: 0}   # real time from start
    parent = {}
    settled = set()
    nodes_expanded = 0
    first_guess = guess_time_left(graph, start, goal, fastest_m_per_s)
    heap = [(first_guess, start)]   # ordered by real time + guess

    while len(heap) > 0:
        _, node = heapq.heappop(heap)

        if node in settled:
            continue
        settled.add(node)
        nodes_expanded = nodes_expanded + 1

        if node == goal:
            path = build_path(parent, start, goal)
            return best_time[goal], path, nodes_expanded

        for road in graph.roads_from(node):
            neighbour = road.to_id
            new_time = best_time[node] + road.travel_time()
            if neighbour not in best_time or new_time < best_time[neighbour]:
                best_time[neighbour] = new_time
                parent[neighbour] = node
                guess = guess_time_left(graph, neighbour, goal, fastest_m_per_s)
                heapq.heappush(heap, (new_time + guess, neighbour))

    return None, [], nodes_expanded
