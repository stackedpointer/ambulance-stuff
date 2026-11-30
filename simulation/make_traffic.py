"""
Makes the everyday traffic for the simulator: a list of car trips,
each with a start time, a start road and an end road.

How busy it is follows config.TRAFFIC_PROFILE (quiet -> rush hour -> easing).
Different seeds give different trips, so we can train on some runs
and test on others.
"""

import os
import random

import config
from city.geo import distance_meters
from simulation.sumo_network import edge_id, network_folder


# Share of peak traffic at a given second of the simulation.
def traffic_level(second):
    minute = second / 60
    level = config.TRAFFIC_PROFILE[0][1]
    for start_minute, share in config.TRAFFIC_PROFILE:
        if minute >= start_minute:
            level = share
    return level


# Picks a random trip that is at least MIN_TRIP_METERS long (straight line).
def pick_trip(graph, all_roads, rng):
    for attempt in range(20):
        first = rng.choice(all_roads)
        last = rng.choice(all_roads)
        a = graph.intersections[first.from_id]
        b = graph.intersections[last.to_id]
        if distance_meters(a.lat, a.lon, b.lat, b.lon) >= config.MIN_TRIP_METERS:
            return first, last
    return first, last


# Writes the trips file and returns its path.
def write_trips(graph, seed):
    rng = random.Random(seed)
    all_roads = []
    road_km = 0.0
    for node_id in graph.roads_out:
        for road in graph.roads_out[node_id]:
            all_roads.append(road)
            road_km = road_km + road.length_m / 1000

    peak_per_hour = config.PEAK_CARS_PER_HOUR_PER_ROAD_KM * road_km
    file_path = os.path.join(network_folder(graph), "trips_seed%d.rou.xml" % seed)

    with open(file_path, "w") as f:
        f.write("<routes>\n")
        f.write('  <vType id="car" vClass="passenger"/>\n')

        # "owed" builds up a fraction of a car every second; when it reaches 1
        # we send a car. This gives a smooth, exact number of cars per hour.
        owed = 0.0
        car_number = 0
        for second in range(config.SIM_SECONDS):
            owed = owed + traffic_level(second) * peak_per_hour / 3600
            while owed >= 1:
                first, last = pick_trip(graph, all_roads, rng)
                f.write('  <trip id="car%d" type="car" depart="%d" from="%s" to="%s" '
                        'departLane="best" departSpeed="max"/>\n'
                        % (car_number, second,
                           edge_id(first.from_id, first.to_id),
                           edge_id(last.from_id, last.to_id)))
                car_number = car_number + 1
                owed = owed - 1

        f.write("</routes>\n")
    return file_path
