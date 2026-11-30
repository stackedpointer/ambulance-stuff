"""
Tests for the simulator helpers and ML feature building
(fast ones only: they don't run SUMO or train anything).
"""

import config
from city.grid_city import make_grid_city
from city.road_graph import Road
from ml.features import FEATURE_NAMES, make_feature_row
from simulation.make_traffic import traffic_level
from simulation.sumo_network import edge_id, edge_lookup, find_signal_nodes


def test_edge_lookup_has_every_road():
    city = make_grid_city(5)
    lookup = edge_lookup(city)
    assert len(lookup) == city.road_count()
    road = lookup[edge_id(0, 1)]
    assert road.from_id == 0 and road.to_id == 1


def test_signals_only_where_main_roads_cross_or_join():
    city = make_grid_city(9)
    signals = find_signal_nodes(city)
    # Corner (0,0) has only 2 neighbours: no light.
    assert 0 not in signals
    # (4,4) is where two main roads cross: light.
    assert 4 * 9 + 4 in signals
    # (2,2) is two residential streets: no light.
    assert 2 * 9 + 2 not in signals


def test_traffic_level_follows_profile():
    assert traffic_level(0) == config.TRAFFIC_PROFILE[0][1]
    peak_minute = config.TRAFFIC_PROFILE[2][0]
    assert traffic_level(peak_minute * 60) == config.TRAFFIC_PROFILE[2][1]


def test_feature_row_matches_names():
    road = Road(1, 2, 360, 36, "primary")
    row = make_feature_row(road, True, (4, 5.0, 2), 60, 120)
    assert len(row) == len(FEATURE_NAMES)
    values = dict(zip(FEATURE_NAMES, row))
    assert values["free_flow_s"] == 36          # 360 m at 10 m/s
    assert values["mean_speed_kmh"] == 18       # 5 m/s
    assert values["ends_at_signal"] == 1
    assert values["lookahead_s"] == 60
