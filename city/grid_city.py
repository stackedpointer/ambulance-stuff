"""
A small made-up grid city. Used by tests so they run without
downloading anything, and as a backup if the real map is missing.

Every 4th row and column is a main road (faster, two lanes);
the rest are small residential streets.
"""

import random

import config
from city.road_graph import RoadGraph, Road

BLOCK_METERS = 400
DEGREES_PER_METER = 1 / 111000   # rough, good enough for a test city
MAIN_ROAD_EVERY = 4


def node_id_at(row, col, size):
    return row * size + col


# Main road if the street runs along a row/column that is a multiple of 4.
def road_type_for(line_number):
    if line_number % MAIN_ROAD_EVERY == 0:
        return "primary"
    return "residential"


# Builds a size x size grid. Every street is two-way.
# Each road gets a random congestion between 1.0 and max_congestion
# (used by search tests; the traffic simulator ignores it).
def make_grid_city(size, max_congestion=3.0, seed=1):
    rng = random.Random(seed)
    graph = RoadGraph()
    graph.name = "grid" + str(size)

    for row in range(size):
        for col in range(size):
            lat = 28.60 + row * BLOCK_METERS * DEGREES_PER_METER
            lon = 77.35 + col * BLOCK_METERS * DEGREES_PER_METER
            graph.add_intersection(node_id_at(row, col, size), lat, lon)

    for row in range(size):
        for col in range(size):
            here = node_id_at(row, col, size)
            streets = []
            if col + 1 < size:
                # east-west street, runs along this row
                streets.append((node_id_at(row, col + 1, size), road_type_for(row)))
            if row + 1 < size:
                # north-south street, runs along this column
                streets.append((node_id_at(row + 1, col, size), road_type_for(col)))

            for there, road_type in streets:
                speed = config.SPEED_BY_ROAD_TYPE[road_type]
                road_there = Road(here, there, BLOCK_METERS, speed, road_type)
                road_back = Road(there, here, BLOCK_METERS, speed, road_type)
                road_there.congestion = rng.uniform(1.0, max_congestion)
                road_back.congestion = rng.uniform(1.0, max_congestion)
                graph.add_road(road_there)
                graph.add_road(road_back)

    return graph
