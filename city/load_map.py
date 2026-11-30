"""
Downloads the real Noida road map from OpenStreetMap (using OSMnx)
and turns it into our own RoadGraph.

We only use OSMnx for the download. Everything after that
(searching, routing, scheduling) is our own code.

Run it directly to download and save the map:
    python -m city.load_map
"""

import os

import config
from city.road_graph import RoadGraph, Road, load_graph
from city.grid_city import make_grid_city


# OSMnx sometimes gives a list of road types for one road.
# We just take the first one, and drop "_link" (slip roads),
# so "primary_link" is treated like "primary".
def clean_road_type(raw_type):
    if isinstance(raw_type, list):
        raw_type = raw_type[0]
    if raw_type is None:
        return "unclassified"
    return raw_type.replace("_link", "")


def speed_for_road_type(road_type):
    if road_type in config.SPEED_BY_ROAD_TYPE:
        return config.SPEED_BY_ROAD_TYPE[road_type]
    return config.DEFAULT_SPEED_KMH


def clean_name(raw_name):
    if isinstance(raw_name, list):
        return raw_name[0]
    if raw_name is None:
        return ""
    return str(raw_name)


# Downloads the map and converts it. Returns a RoadGraph.
def download_map():
    import osmnx  # imported here so the rest of the project works without it

    osmnx.settings.requests_timeout = 30   # give up quickly if the server is unreachable
    print("Downloading road map from OpenStreetMap...")
    osm_graph = osmnx.graph_from_point(
        (config.MAP_CENTER_LAT, config.MAP_CENTER_LON),
        dist=config.MAP_RADIUS_METERS,
        network_type="drive",
    )
    # Keep only the part where you can drive from anywhere to anywhere.
    osm_graph = osmnx.truncate.largest_component(osm_graph, strongly=True)

    graph = RoadGraph()
    graph.name = "noida"
    for node_id, info in osm_graph.nodes(data=True):
        graph.add_intersection(node_id, info["y"], info["x"])

    # OSM can have two parallel roads between the same two nodes.
    # We keep only the faster one so each (from, to) pair has one road.
    best_road = {}
    for from_id, to_id, info in osm_graph.edges(data=True):
        road_type = clean_road_type(info.get("highway"))
        road = Road(
            from_id, to_id,
            info["length"],
            speed_for_road_type(road_type),
            road_type,
            clean_name(info.get("name")),
        )
        key = (from_id, to_id)
        if key not in best_road:
            best_road[key] = road
        elif road.travel_time() < best_road[key].travel_time():
            best_road[key] = road

    for key in best_road:
        graph.add_road(best_road[key])

    print("Got", graph.node_count(), "intersections and", graph.road_count(), "roads")
    return graph


# Loads the map from disk, downloading it the first time.
def get_map():
    if not os.path.exists(config.MAP_FILE):
        os.makedirs(os.path.dirname(config.MAP_FILE), exist_ok=True)
        graph = download_map()
        graph.save(config.MAP_FILE)
        return graph
    return load_graph(config.MAP_FILE)


# What every other file should call: the real map if we can get it,
# otherwise the made-up grid city, so the project always runs.
def get_city():
    try:
        return get_map()
    except Exception as error:
        print("Could not get the real map:", error)
        print("Using the made-up grid city instead.")
        return make_grid_city(config.GRID_CITY_SIZE)


if __name__ == "__main__":
    city = get_map()
    print("Map ready:", city.node_count(), "intersections,", city.road_count(), "roads")
