"""
Smart Green Corridor - terminal demo.

Plays out the emergencies in data/scenario.json on the Noida map, in
rush-hour traffic. For every call it prints, live:
  - which ambulance is sent (the closest free one) and the roads it takes
  - each traffic light turning green for it, and any stop at a red light
  - which hospital is chosen (lowest drive + waiting time) and the route there
At the end: a summary table, and a map picture of every route
(output/scenario_map.png).

Run setup_model.py once first. Then:  python main.py
"""

import os

import config
from city.load_map import get_city
from dispatch.scenario import Scenario
from dispatch.show_routes import save_map
from signals.green_corridor import clock
from simulation.scenario_run import ScenarioRun


def describe(text, value):
    return "%-24s %s" % (text, value)


def print_summary(scenario):
    print()
    print("=" * 96)
    print("Summary")
    print()
    print("  %-3s %-8s %-30s %-7s %-10s %-12s %-30s %s"
          % ("#", "kind", "place", "called", "waited", "at scene", "hospital", "stops at red"))
    for emergency in scenario.emergencies:
        if emergency.at_hospital_at is None:
            print("  %-3d %-8s %-30s not finished" % (emergency.number, emergency.kind, emergency.place))
            continue
        waited = (emergency.dispatched_at - emergency.call_time) / 60
        at_scene = (emergency.at_scene_at - emergency.call_time) / 60
        print("  %-3d %-8s %-30s %-7s %-10s %-12s %-30s %d"
              % (emergency.number, emergency.kind, emergency.place[:30], clock(emergency.call_time)[:-3],
                 "%.1f min" % waited, "%.1f min" % at_scene, emergency.hospital, emergency.light_stops))
    print()
    print("  waited   = time before an ambulance was free to go")
    print("  at scene = time from the call until the ambulance arrived")
    print("=" * 96)


def main():
    city = get_city()
    scenario = Scenario(city)
    print("Smart Green Corridor")
    print(describe("Map:", "%s, %d intersections, %d roads" % (city.name, city.node_count(), city.road_count())))
    print(describe("Ambulances:", "%d, one at each station" % len(scenario.stations)))
    print(describe("Hospitals:", len(scenario.hospitals)))
    print(describe("Emergency calls:", len(scenario.emergencies)))
    print(describe("Green lights:", "timed from the ML arrival range, %d%% sure" % (config.CONFIDENCE * 100)))
    print()

    run = ScenarioRun(city, scenario)
    run.run()
    print_summary(scenario)

    map_file = os.path.join(config.OUTPUT_FOLDER, "scenario_map.png")
    save_map(city, scenario, run.legs, map_file)
    print("Map of every route saved to", map_file)


if __name__ == "__main__":
    main()
