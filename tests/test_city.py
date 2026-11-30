"""
Tests for the road graph, saving/loading, and the KD-tree.
"""

import os
import random
import tempfile

from city.road_graph import load_graph
from city.grid_city import make_grid_city
from city.nearest_node import NearestNodeFinder, nearest_by_checking_all
from city.geo import distance_meters


def test_grid_counts():
    city = make_grid_city(10)
    assert city.node_count() == 100
    # 10x10 grid: 2 * 10 * 9 = 180 streets, two ways each = 360 roads
    assert city.road_count() == 360


def test_reverse_list_mirrors_forward_list():
    city = make_grid_city(6)
    for node_id in city.all_node_ids():
        for road in city.roads_from(node_id):
            assert road in city.roads_into(road.to_id)


def test_save_and_load_keep_everything():
    city = make_grid_city(5)
    folder = tempfile.mkdtemp()
    file_path = os.path.join(folder, "city.json")
    city.save(file_path)
    loaded = load_graph(file_path)
    assert loaded.node_count() == city.node_count()
    assert loaded.road_count() == city.road_count()


def test_distance_one_degree_latitude():
    # One degree of latitude is about 111 km.
    meters = distance_meters(28.0, 77.0, 29.0, 77.0)
    assert 110000 < meters < 112000


def test_kd_tree_matches_checking_every_point():
    city = make_grid_city(20, seed=4)
    finder = NearestNodeFinder(city)
    rng = random.Random(9)
    for _ in range(500):
        lat = rng.uniform(28.59, 28.68)
        lon = rng.uniform(77.34, 77.43)
        fast_answer = finder.nearest(lat, lon)
        slow_answer = nearest_by_checking_all(city, lat, lon)
        fast_point = city.intersections[fast_answer]
        slow_point = city.intersections[slow_answer]
        # Two points can tie, so compare distances, not ids.
        fast_dist = distance_meters(lat, lon, fast_point.lat, fast_point.lon)
        slow_dist = distance_meters(lat, lon, slow_point.lat, slow_point.lon)
        assert abs(fast_dist - slow_dist) < 0.01


def test_kd_tree_checks_few_points():
    city = make_grid_city(30)   # 900 intersections
    finder = NearestNodeFinder(city)
    finder.nearest(28.65, 77.40)
    assert finder.nodes_checked < 100
