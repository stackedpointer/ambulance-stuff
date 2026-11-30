"""
The inputs ("features") the arrival-time model sees for one road.

Everything here can be known BEFORE the ambulance reaches the road:
  - facts about the road (length, speed limit, lanes, type, signal at the end)
  - the time of day
  - how far ahead we are predicting (lookahead)
  - what the road looked like at the last snapshot
    (how many cars, their average speed, how many were stopped)

The answer the model learns ("target") is how many seconds the road
really took, including any wait at the traffic light at the end.
"""

import config
from simulation.sumo_network import lanes_for

FEATURE_NAMES = [
    "length_m",
    "speed_limit_kmh",
    "lanes",
    "road_type_code",
    "ends_at_signal",
    "free_flow_s",
    "time_of_day_min",
    "lookahead_s",
    "cars_on_road",
    "mean_speed_kmh",
    "stopped_cars",
]

ROAD_TYPE_CODES = {
    "motorway": 0, "trunk": 1, "primary": 2, "secondary": 3,
    "tertiary": 4, "residential": 5, "unclassified": 6,
    "living_street": 7, "service": 8,
}


def road_type_code(road_type):
    if road_type in ROAD_TYPE_CODES:
        return ROAD_TYPE_CODES[road_type]
    return 9


# One snapshot entry is (cars on road, mean speed in m/s, stopped cars).
# sim_second is the time the prediction is made for (when the car enters).
def make_feature_row(road, ends_at_signal, snapshot_entry, lookahead_s, sim_second):
    cars, mean_speed_m_s, stopped = snapshot_entry
    free_flow = road.length_m / (road.speed_kmh / 3.6)
    clock_minutes = config.SIM_START_CLOCK_MINUTES + sim_second / 60

    row = [
        road.length_m,
        road.speed_kmh,
        lanes_for(road),
        road_type_code(road.road_type),
        1 if ends_at_signal else 0,
        free_flow,
        clock_minutes,
        lookahead_s,
        cars,
        mean_speed_m_s * 3.6,
        stopped,
    ]
    return row
