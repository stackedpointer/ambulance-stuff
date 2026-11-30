"""
One-time setup: prepares everything main.py needs.

  1. Gets the Noida road map (downloads it once; falls back to a grid city).
  2. Builds the traffic-simulator network.
  3. Records how long roads take in simulated traffic (3 runs at once).
  4. Trains the arrival-time model (low / middle / high).
  5. Calibrates the route ranges so "90% sure" means 90%.

Takes about 25 minutes on the Noida map. The trained model is saved in
data/models/, so you only run this again if you change the map or traffic.

Run:  python setup_model.py
"""

import time

from city.load_map import get_city
from ml import calibrate, make_dataset, train_eta
from simulation.sumo_network import build_network


def step(number, text):
    print()
    print("=" * 60)
    print("Step %d of 5: %s" % (number, text))
    print("=" * 60)


def main():
    started = time.time()

    step(1, "road map")
    city = get_city()
    print("Map:", city.name, "-", city.node_count(), "intersections,", city.road_count(), "roads")

    step(2, "traffic-simulator network")
    print("Network file:", build_network(city))

    step(3, "recording road times in simulated traffic")
    make_dataset.main()

    step(4, "training the arrival-time model")
    train_eta.main()

    step(5, "calibrating route ranges")
    calibrate.main()

    minutes = (time.time() - started) / 60
    print()
    print("Setup finished in %.0f minutes. Now run:  python main.py" % minutes)


if __name__ == "__main__":
    main()
