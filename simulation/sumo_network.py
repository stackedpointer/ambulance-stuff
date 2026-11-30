"""
Turns our RoadGraph into a road network the SUMO traffic simulator can run.

We write two simple XML files (one line per intersection, one line per
road) and let SUMO's own tool "netconvert" build the full network.
So the simulator always uses exactly the same roads as our own code.

Traffic lights: SUMO needs to know which junctions have them. OSM data
in India rarely says so, so we use a simple rule: a junction gets a light
if 3 or more different roads meet there and at least one is a main road.
"""

import os
import subprocess

import config
from city.geo import to_flat_xy

MAIN_ROAD_TYPES = ["motorway", "trunk", "primary", "secondary", "tertiary"]


def edge_id(from_id, to_id):
    return "e_" + str(from_id) + "_" + str(to_id)


def node_name(node_id):
    return "n_" + str(node_id)


def lanes_for(road):
    if road.road_type in ["motorway", "trunk", "primary"]:
        return 2
    return 1


# Returns the set of intersection ids that get a traffic light.
def find_signal_nodes(graph):
    signal_nodes = set()
    for node_id in graph.intersections:
        neighbours = set()
        has_main_road = False

        for road in graph.roads_from(node_id):
            neighbours.add(road.to_id)
            if road.road_type in MAIN_ROAD_TYPES:
                has_main_road = True
        for road in graph.roads_into(node_id):
            neighbours.add(road.from_id)
            if road.road_type in MAIN_ROAD_TYPES:
                has_main_road = True

        if len(neighbours) >= 3 and has_main_road:
            signal_nodes.add(node_id)
    return signal_nodes


# Dictionary: SUMO edge id -> our Road object.
def edge_lookup(graph):
    lookup = {}
    for node_id in graph.roads_out:
        for road in graph.roads_out[node_id]:
            lookup[edge_id(road.from_id, road.to_id)] = road
    return lookup


def sumo_tool(name):
    import sumo
    return os.path.join(sumo.SUMO_HOME, "bin", name)


def network_folder(graph):
    return os.path.join(config.SUMO_FOLDER, graph.name)


def write_node_file(graph, file_path, signal_nodes):
    first_id = graph.all_node_ids()[0]
    origin_lat = graph.intersections[first_id].lat
    origin_lon = graph.intersections[first_id].lon

    with open(file_path, "w") as f:
        f.write("<nodes>\n")
        for node_id in graph.intersections:
            point = graph.intersections[node_id]
            x, y = to_flat_xy(point.lat, point.lon, origin_lat, origin_lon)
            if node_id in signal_nodes:
                kind = "traffic_light"
            else:
                kind = "priority"
            f.write('  <node id="%s" x="%.2f" y="%.2f" type="%s"/>\n'
                    % (node_name(node_id), x, y, kind))
        f.write("</nodes>\n")


def write_edge_file(graph, file_path):
    with open(file_path, "w") as f:
        f.write("<edges>\n")
        for node_id in graph.roads_out:
            for road in graph.roads_out[node_id]:
                f.write('  <edge id="%s" from="%s" to="%s" numLanes="%d" speed="%.2f" length="%.2f"/>\n'
                        % (edge_id(road.from_id, road.to_id),
                           node_name(road.from_id), node_name(road.to_id),
                           lanes_for(road), road.speed_kmh / 3.6, road.length_m))
        f.write("</edges>\n")


# Builds the SUMO network once and returns the path of the .net.xml file.
def build_network(graph):
    folder = network_folder(graph)
    net_file = os.path.join(folder, "city.net.xml")
    if os.path.exists(net_file):
        return net_file

    os.makedirs(folder, exist_ok=True)
    node_file = os.path.join(folder, "city.nod.xml")
    edge_file = os.path.join(folder, "city.edg.xml")
    signal_nodes = find_signal_nodes(graph)
    write_node_file(graph, node_file, signal_nodes)
    write_edge_file(graph, edge_file)

    print("Building SUMO network with", len(signal_nodes), "traffic lights...")
    command = [
        sumo_tool("netconvert"),
        "--node-files", node_file,
        "--edge-files", edge_file,
        "--output-file", net_file,
        "--tls.cycle.time", str(config.SIGNAL_CYCLE_SECONDS),
        "--offset.disable-normalization", "true",
        "--no-warnings", "true",
    ]
    subprocess.run(command, check=True)
    return net_file
