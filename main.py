"""
Terminal demo: one ambulance, in rush-hour traffic, with a green corridor.

It prints what happens, live:
  - the ambulance being sent, and its route
  - each traffic light going yellow, then green for it, then back to normal
  - any time the ambulance has to stop at a red light
  - its arrival

Run:
    python main.py            our method (ranges, 90% sure)
    python main.py fixed      fixed margins (what most systems do)
    python main.py none       no help at all

Then compare the "waiting at lights" number at the end.
"""

import sys

import config
from city.load_map import get_city
from simulation.corridor_run import CorridorRun, plan_ambulance_trips

DEMO_SEED = 21


def main():
    mode = "ours"
    if len(sys.argv) > 1:
        mode = sys.argv[1]
    if mode not in ["ours", "fixed", "none"]:
        print("Mode must be ours, fixed or none")
        return

    city = get_city()
    print("City:", city.name, "-", city.node_count(), "intersections,", city.road_count(), "roads")
    print("Mode:", mode)
    print()

    # One ambulance, leaving at the busiest time (the 30-minute mark).
    all_trips = plan_ambulance_trips(city, DEMO_SEED)
    depart, start, goal = all_trips[0]
    one_trip = [(30 * 60, start, goal)]

    run = CorridorRun(city, DEMO_SEED, mode, config.CONFIDENCE, verbose=True,
                      ambulance_trips=one_trip, stop_when_done=True)
    results = run.run()

    print()
    if len(results["ambulances"]) == 0:
        print("The ambulance did not arrive.")
        return
    ambulance = results["ambulances"][0]
    print("Summary (%s)" % mode)
    print("  trip time:               %d s" % ambulance.trip_time)
    print("  waiting at lights:       %d s (%d stops)" % (ambulance.light_wait_seconds, ambulance.light_stops))
    print("  stopped anywhere:        %d s" % ambulance.stopped_seconds)
    print("  lights held green:       %d (total %d s)" % (results["windows_used"], results["held_seconds"]))


if __name__ == "__main__":
    main()
