"""
Runs one emergency route from start to finish (week 1 version).

What it does now:
  1. Loads the Noida road map (downloads it the first time).
  2. Snaps two GPS points to the nearest intersections (KD-tree).
  3. Finds the fastest route with A* and with Dijkstra.
  4. Prints the route and how much work each search did.

Later weeks add: ML arrival-time ranges, green windows, the
traffic simulator, many emergencies, and hospital choice.

Run:  python main.py
"""

import os

import config
from city.load_map import get_map
from city.grid_city import make_grid_city
from city.nearest_node import NearestNodeFinder
from search.astar import astar
from search.dijkstra import fastest_route

# Two example points inside the downloaded area.
INCIDENT_LAT, INCIDENT_LON = 28.5850, 77.3350    # near Sector 27
HOSPITAL_LAT, HOSPITAL_LON = 28.6180, 77.3730    # near Sector 62


def load_city():
    try:
        return get_map()
    except Exception as error:
        print("Could not get the real map:", error)
        print("Using a 20x20 made-up grid city instead.")
        return make_grid_city(20)


# Road names along the path, without repeating the same road twice in a row.
def road_names_on_path(city, path):
    names = []
    for index in range(len(path) - 1):
        for road in city.roads_from(path[index]):
            if road.to_id == path[index + 1]:
                name = road.name
                if name == "":
                    name = "(unnamed " + road.road_type + ")"
                if len(names) == 0 or names[-1] != name:
                    names.append(name)
    return names


def main():
    city = load_city()
    print("City:", city.node_count(), "intersections,", city.road_count(), "roads")

    finder = NearestNodeFinder(city)
    start = finder.nearest(INCIDENT_LAT, INCIDENT_LON)
    goal = finder.nearest(HOSPITAL_LAT, HOSPITAL_LON)
    print("Incident snapped to intersection", start)
    print("Hospital snapped to intersection", goal)

    a_time, a_path, a_work = astar(city, start, goal)
    d_time, d_path, d_work = fastest_route(city, start, goal)

    if a_time is None:
        print("No route found.")
        return

    print()
    print("Fastest route: %.0f seconds (%.1f minutes)" % (a_time, a_time / 60))
    print("Intersections on route:", len(a_path))
    print("Roads taken:")
    for name in road_names_on_path(city, a_path):
        print("   -", name)
    print()
    print("Dijkstra looked at", d_work, "intersections")
    print("A*       looked at", a_work, "intersections")
    print("Same answer:", abs(a_time - d_time) < 1e-6)


if __name__ == "__main__":
    main()
