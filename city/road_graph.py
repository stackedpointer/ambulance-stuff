"""
The city as a graph.

- An Intersection is a node.
- A Road is a one-way directed edge. A two-way street is two Roads.
- RoadGraph stores roads in two adjacency lists:
    roads_out[node] = roads that leave this node   (normal direction)
    roads_in[node]  = roads that arrive at this node (reverse direction)
  The reverse list lets us search backwards from an incident,
  which is how dispatch finds the closest ambulance in one search.
"""

import json
import os


class Intersection:
    def __init__(self, node_id, lat, lon):
        self.id = node_id
        self.lat = lat
        self.lon = lon


class Road:
    def __init__(self, from_id, to_id, length_m, speed_kmh, road_type="", name=""):
        self.from_id = from_id
        self.to_id = to_id
        self.length_m = length_m
        self.speed_kmh = speed_kmh
        self.road_type = road_type
        self.name = name
        # 1.0 = empty road, 2.0 = takes twice as long. Never below 1.0.
        self.congestion = 1.0

    # Time in seconds to drive this road right now.
    def travel_time(self):
        speed_m_per_s = self.speed_kmh / 3.6
        free_flow_time = self.length_m / speed_m_per_s
        return free_flow_time * self.congestion


class RoadGraph:
    def __init__(self):
        self.name = "city"        # used to name saved files (e.g. "noida")
        self.intersections = {}   # node id -> Intersection
        self.roads_out = {}       # node id -> list of Roads leaving it
        self.roads_in = {}        # node id -> list of Roads arriving at it
        self.fastest_kmh = 0      # fastest speed on any road (A* needs it)

    def add_intersection(self, node_id, lat, lon):
        self.intersections[node_id] = Intersection(node_id, lat, lon)
        self.roads_out[node_id] = []
        self.roads_in[node_id] = []

    def add_road(self, road):
        self.roads_out[road.from_id].append(road)
        self.roads_in[road.to_id].append(road)
        if road.speed_kmh > self.fastest_kmh:
            self.fastest_kmh = road.speed_kmh

    # Roads you can drive along starting from this node.
    def roads_from(self, node_id):
        return self.roads_out[node_id]

    # Roads that end at this node (used for backwards search).
    def roads_into(self, node_id):
        return self.roads_in[node_id]

    def node_count(self):
        return len(self.intersections)

    def road_count(self):
        total = 0
        for node_id in self.roads_out:
            total = total + len(self.roads_out[node_id])
        return total

    def all_node_ids(self):
        return list(self.intersections.keys())

    # Fastest speed on any road. A* needs this for its heuristic.
    def max_speed_kmh(self):
        return self.fastest_kmh

    # ------------------------------------------------------------
    # Saving and loading, so we download the map only once.
    # ------------------------------------------------------------
    def save(self, file_path):
        data = {"intersections": [], "roads": []}
        for node_id in self.intersections:
            point = self.intersections[node_id]
            data["intersections"].append([point.id, point.lat, point.lon])
        for node_id in self.roads_out:
            for road in self.roads_out[node_id]:
                data["roads"].append([
                    road.from_id, road.to_id, round(road.length_m, 2),
                    road.speed_kmh, road.road_type, road.name,
                ])
        with open(file_path, "w") as f:
            json.dump(data, f)


def load_graph(file_path):
    with open(file_path) as f:
        data = json.load(f)

    graph = RoadGraph()
    graph.name = os.path.splitext(os.path.basename(file_path))[0]
    for item in data["intersections"]:
        graph.add_intersection(item[0], item[1], item[2])
    for item in data["roads"]:
        road = Road(item[0], item[1], item[2], item[3], item[4], item[5])
        graph.add_road(road)
    return graph
