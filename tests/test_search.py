"""
Tests for Dijkstra and A*.

The first test is the 3x3 worked example from the old report
(Section 3.8), traced by hand, so we know the exact right answer.
"""

import os
import random

import pytest

import config
from city.road_graph import RoadGraph, Road, load_graph
from city.grid_city import make_grid_city
from search.dijkstra import dijkstra, build_path, fastest_route
from search.astar import astar


# ------------------------------------------------------------
# The hand-traced 3x3 city:
#
#   A --36-- B --54-- C
#   |        |        |
#   36      108       36
#   |        |        |
#   D --36-- E --36-- F
#   |        |        |
#   90       36       36
#   |        |        |
#   G --36-- H --72-- I   (incident at I)
#
# Every block is 400 m at 40 km/h = 36 s when empty.
# Slower roads have congestion: B-E x3.0, D-G x2.5, H-I x2.0, B-C x1.5
# ------------------------------------------------------------
def make_report_city():
    names = ["A", "B", "C", "D", "E", "F", "G", "H", "I"]
    graph = RoadGraph()
    for index in range(len(names)):
        row = index // 3
        col = index % 3
        lat = 28.60 - row * 400 / 111000
        lon = 77.35 + col * 400 / 111000
        graph.add_intersection(names[index], lat, lon)

    streets = [
        ("A", "B", 1.0), ("B", "C", 1.5),
        ("D", "E", 1.0), ("E", "F", 1.0),
        ("G", "H", 1.0), ("H", "I", 2.0),
        ("A", "D", 1.0), ("D", "G", 2.5),
        ("B", "E", 3.0), ("E", "H", 1.0),
        ("C", "F", 1.0), ("F", "I", 1.0),
    ]
    for one_end, other_end, congestion in streets:
        road_there = Road(one_end, other_end, 400, 40)
        road_back = Road(other_end, one_end, 400, 40)
        road_there.congestion = congestion
        road_back.congestion = congestion
        graph.add_road(road_there)
        graph.add_road(road_back)
    return graph


def test_report_example_backwards_dispatch():
    city = make_report_city()
    # Search backwards from the incident at I.
    result = dijkstra(city, "I", backwards=True)

    # Ambulance at G should take 108 s, ambulance at A 144 s.
    assert round(result.best_time["G"]) == 108
    assert round(result.best_time["A"]) == 144

    # Backwards search: parent links point TOWARDS the incident,
    # so walking parents from G gives the forward route G -> H -> I.
    route = [ "G" ]
    node = "G"
    while node != "I":
        node = result.parent[node]
        route.append(node)
    assert route == ["G", "H", "I"]


def test_report_example_forward_route():
    city = make_report_city()
    time, path, _ = fastest_route(city, "G", "I")
    assert round(time) == 108
    assert path == ["G", "H", "I"]


def test_astar_matches_dijkstra_on_report_city():
    city = make_report_city()
    for start in city.all_node_ids():
        for goal in city.all_node_ids():
            d_time, _, _ = fastest_route(city, start, goal)
            a_time, _, _ = astar(city, start, goal)
            assert abs(d_time - a_time) < 1e-6


def test_path_to_self():
    city = make_report_city()
    time, path, _ = fastest_route(city, "E", "E")
    assert time == 0
    assert path == ["E"]


def test_astar_matches_dijkstra_on_random_grid():
    city = make_grid_city(15, seed=7)
    rng = random.Random(3)
    nodes = city.all_node_ids()
    for _ in range(100):
        start = rng.choice(nodes)
        goal = rng.choice(nodes)
        d_time, d_path, _ = fastest_route(city, start, goal)
        a_time, a_path, _ = astar(city, start, goal)
        assert abs(d_time - a_time) < 1e-6
        assert a_path[0] == start and a_path[-1] == goal


def test_path_time_adds_up():
    city = make_grid_city(10, seed=2)
    time, path, _ = astar(city, 0, 99)
    total = 0
    for index in range(len(path) - 1):
        for road in city.roads_from(path[index]):
            if road.to_id == path[index + 1]:
                total = total + road.travel_time()
    assert abs(total - time) < 1e-6


@pytest.mark.skipif(not os.path.exists(config.MAP_FILE), reason="real map not downloaded")
def test_astar_matches_dijkstra_on_real_map():
    city = load_graph(config.MAP_FILE)
    rng = random.Random(config.RANDOM_SEED)
    nodes = city.all_node_ids()
    for _ in range(50):
        start = rng.choice(nodes)
        goal = rng.choice(nodes)
        d_time, _, _ = fastest_route(city, start, goal)
        a_time, _, _ = astar(city, start, goal)
        assert d_time is not None
        assert abs(d_time - a_time) < 1e-6
