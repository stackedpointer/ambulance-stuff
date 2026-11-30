"""
Dijkstra's shortest path, using a min-heap.

Edge weight = travel time in seconds (always positive),
so Dijkstra always gives the fastest route.

"Lazy deletion": Python's heapq can't lower a value already in the
heap. So when we find a faster time we just push a new entry, and
when an old, slower entry is popped later we skip it.
"""

import heapq


class SearchResult:
    def __init__(self):
        self.best_time = {}      # node id -> fastest time found (seconds)
        self.parent = {}         # node id -> node we came from
        self.nodes_expanded = 0  # how many nodes were settled (work done)


# Fastest times from start.
# - goal: if given, stop as soon as the goal is settled.
# - backwards: if True, follow roads in reverse. Then best_time[x]
#   is the time to drive FROM x TO start. Dispatch uses this to
#   find the closest ambulance with one search from the incident.
def dijkstra(graph, start, goal=None, backwards=False):
    result = SearchResult()
    result.best_time[start] = 0
    settled = set()
    heap = [(0, start)]

    while len(heap) > 0:
        time_so_far, node = heapq.heappop(heap)

        if node in settled:
            continue  # old, slower entry (lazy deletion)
        settled.add(node)
        result.nodes_expanded = result.nodes_expanded + 1

        if node == goal:
            break

        if backwards:
            roads = graph.roads_into(node)
        else:
            roads = graph.roads_from(node)

        for road in roads:
            if backwards:
                neighbour = road.from_id
            else:
                neighbour = road.to_id

            new_time = time_so_far + road.travel_time()
            if neighbour not in result.best_time or new_time < result.best_time[neighbour]:
                result.best_time[neighbour] = new_time
                result.parent[neighbour] = node
                heapq.heappush(heap, (new_time, neighbour))

    return result


# Walks parent links back from goal to start, then flips the list.
# Returns [] if goal was never reached.
def build_path(parent, start, goal):
    if goal != start and goal not in parent:
        return []
    path = [goal]
    node = goal
    while node != start:
        node = parent[node]
        path.append(node)
    path.reverse()
    return path


# Convenience: fastest route from start to goal.
# Returns (travel time, path, nodes expanded).
def fastest_route(graph, start, goal):
    result = dijkstra(graph, start, goal)
    if goal not in result.best_time:
        return None, [], result.nodes_expanded
    path = build_path(result.parent, start, goal)
    return result.best_time[goal], path, result.nodes_expanded
