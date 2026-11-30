"""
Loads the fixed scenario (data/scenario.json): ambulance stations,
hospitals and the list of emergency calls.

Every location is a GPS point; the KD-tree snaps it to the nearest
junction on the map.
"""

import json

import config
from city.nearest_node import NearestNodeFinder


class Hospital:
    def __init__(self, info, node):
        self.name = info["name"]
        self.node = node
        self.treats = info["treats"]
        self.wait_minutes = info["wait_minutes"]   # how long until a doctor sees the patient


class Emergency:
    def __init__(self, number, info, node):
        self.number = number
        self.kind = info["kind"]
        self.place = info["place"]
        self.node = node
        self.call_time = clock_to_second(info["time"])
        self.priority = config.PRIORITY_BY_KIND[self.kind]
        # Filled in as the emergency plays out:
        self.ambulance = None
        self.hospital = None
        self.dispatched_at = None
        self.at_scene_at = None
        self.at_hospital_at = None
        self.light_stops = 0


# "8:30:00" -> seconds since the simulation started (8:00 am).
def clock_to_second(text):
    parts = text.split(":")
    seconds = int(parts[0]) * 3600 + int(parts[1]) * 60
    if len(parts) == 3:
        seconds = seconds + int(parts[2])
    return seconds - config.SIM_START_CLOCK_MINUTES * 60


class Scenario:
    def __init__(self, city, file_path=config.SCENARIO_FILE):
        with open(file_path) as f:
            data = json.load(f)
        finder = NearestNodeFinder(city)

        self.stations = []   # (name, node)
        for info in data["stations"]:
            self.stations.append((info["name"], finder.nearest(info["lat"], info["lon"])))

        self.hospitals = []
        for info in data["hospitals"]:
            self.hospitals.append(Hospital(info, finder.nearest(info["lat"], info["lon"])))

        self.emergencies = []
        for info in data["emergencies"]:
            node = finder.nearest(info["lat"], info["lon"])
            self.emergencies.append(Emergency(len(self.emergencies) + 1, info, node))
