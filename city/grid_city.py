"""
A small made-up grid city. Used by tests so they run without
downloading anything, and as a backup if the real map is missing.
"""

import random

from city.road_graph import RoadGraph, Road

BLOCK_METERS = 400
DEGREES_PER_METER = 1 / 111000   # rough, good enough for a test city


def node_id_at(row, col, size):
    return row * size + col


# Builds a size x size grid. Every street is two-way.
# Each road gets a random congestion between 1.0 and max_congestion.
def make_grid_city(size, speed_kmh=40, max_congestion=3.0, seed=1):
    rng = random.Random(seed)
    graph = RoadGraph()

    for row in range(size):
        for col in range(size):
            lat = 28.60 + row * BLOCK_METERS * DEGREES_PER_METER
            lon = 77.35 + col * BLOCK_METERS * DEGREES_PER_METER
            graph.add_intersection(node_id_at(row, col, size), lat, lon)

    for row in range(size):
        for col in range(size):
            here = node_id_at(row, col, size)
            neighbours = []
            if col + 1 < size:
                neighbours.append(node_id_at(row, col + 1, size))
            if row + 1 < size:
                neighbours.append(node_id_at(row + 1, col, size))

            for there in neighbours:
                # one road each way, each with its own traffic
                road_there = Road(here, there, BLOCK_METERS, speed_kmh)
                road_back = Road(there, here, BLOCK_METERS, speed_kmh)
                road_there.congestion = rng.uniform(1.0, max_congestion)
                road_back.congestion = rng.uniform(1.0, max_congestion)
                graph.add_road(road_there)
                graph.add_road(road_back)

    return graph
