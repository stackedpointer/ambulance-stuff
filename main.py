"""
Smart Green Corridor - terminal demo.

Sends ONE ambulance across Noida in rush-hour traffic, three ways at once
(same trip, same traffic):

  ours   green lights timed from the calibrated arrival range (90% sure)
  fixed  green lights at fixed margins around one predicted arrival time
  none   no help: the ambulance waits at red lights like everyone else

While it runs, it prints a live log for "ours": each light going yellow,
green for the ambulance, then back to normal, and any stop at a red light.
At the end it prints a table comparing the three.

Run setup_model.py once first. Then:  python main.py
"""

import multiprocessing

import config
from city.geo import distance_meters
from city.load_map import get_city
from simulation.corridor_run import CorridorRun, plan_ambulance_trips

MODES = ["ours", "fixed", "none"]
MODE_NAMES = {"ours": "ours (90% range)", "fixed": "fixed timing", "none": "no help"}
DEPART_SECOND = 30 * 60   # leave at the busiest time (8:30 am)


def the_trip(city):
    depart, start, goal = plan_ambulance_trips(city, config.DEMO_SEED)[0]
    return start, goal


# Runs one mode. Only "ours" prints its live log.
def run_mode(mode):
    city = get_city()
    start, goal = the_trip(city)
    run = CorridorRun(city, config.DEMO_SEED, mode, config.CONFIDENCE,
                      verbose=(mode == "ours"),
                      ambulance_trips=[(DEPART_SECOND, start, goal)],
                      stop_when_done=True)
    results = run.run()
    if len(results["ambulances"]) == 0:
        return None
    ambulance = results["ambulances"][0]
    return {
        "trip_time": ambulance.trip_time,
        "light_wait": ambulance.light_wait_seconds,
        "light_stops": ambulance.light_stops,
        "lights_held": results["windows_used"],
        "held_seconds": results["held_seconds"],
    }


def print_table(results):
    print()
    print("=" * 72)
    print("Same ambulance, same traffic:")
    print()
    print("  %-18s %10s %22s %16s" % ("", "trip time", "waiting at red lights", "lights held"))
    for mode in MODES:
        result = results[mode]
        if result is None:
            print("  %-18s   did not arrive" % MODE_NAMES[mode])
            continue
        stops = "%d stops" % result["light_stops"]
        if result["light_stops"] == 1:
            stops = "1 stop"
        print("  %-18s %8d s %12d s (%s) %8d (%d s)"
              % (MODE_NAMES[mode], result["trip_time"], result["light_wait"],
                 stops, result["lights_held"], result["held_seconds"]))

    ours = results["ours"]
    none = results["none"]
    if ours is not None and none is not None:
        saved = none["trip_time"] - ours["trip_time"]
        print()
        print("  Green corridor saved %d s (%.1f minutes) compared with no help."
              % (saved, saved / 60))
        print("  (Trip times also vary with the traffic around the ambulance;")
        print("   the red-light column shows the effect of the lights most directly.)")
    print("=" * 72)


def main():
    city = get_city()
    start, goal = the_trip(city)
    a = city.intersections[start]
    b = city.intersections[goal]
    km = distance_meters(a.lat, a.lon, b.lat, b.lon) / 1000

    print("Smart Green Corridor")
    print("City: %s - %d intersections, %d roads" % (city.name, city.node_count(), city.road_count()))
    print("Ambulance trip: %.1f km in a straight line, leaving at 8:30 am (rush hour)" % km)
    print("Running three versions of the same trip at once: ours, fixed timing, no help.")
    print("Simulating traffic up to 8:30 am first, then the live log for 'ours' starts.")
    print()

    with multiprocessing.Pool(len(MODES)) as pool:
        outputs = pool.map(run_mode, MODES)

    results = {}
    for index in range(len(MODES)):
        results[MODES[index]] = outputs[index]
    print_table(results)


if __name__ == "__main__":
    main()
