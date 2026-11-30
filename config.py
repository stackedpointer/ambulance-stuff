"""
Every number you might want to change lives here.
Other files import from this file instead of hard-coding values.
"""

import os

# ---------------------------------------------------------------
# Folders
# ---------------------------------------------------------------
PROJECT_FOLDER = os.path.dirname(os.path.abspath(__file__))
DATA_FOLDER = os.path.join(PROJECT_FOLDER, "data")
MAP_FILE = os.path.join(DATA_FOLDER, "map", "noida.json")

# ---------------------------------------------------------------
# Which part of the city we download
# Centre is between Sector 18 and Sector 62 in Noida.
# ---------------------------------------------------------------
MAP_CENTER_LAT = 28.6020
MAP_CENTER_LON = 77.3500
MAP_RADIUS_METERS = 4000

# ---------------------------------------------------------------
# Speeds (km/h) by OpenStreetMap road type.
# These are typical free-flow speeds in an Indian city,
# not the legal limit. Unknown road types use DEFAULT_SPEED_KMH.
# ---------------------------------------------------------------
SPEED_BY_ROAD_TYPE = {
    "motorway": 80,
    "trunk": 60,
    "primary": 50,
    "secondary": 40,
    "tertiary": 35,
    "residential": 25,
    "unclassified": 25,
    "living_street": 15,
    "service": 15,
}
DEFAULT_SPEED_KMH = 25

# Size of the backup grid city used when the real map is missing.
GRID_CITY_SIZE = 20

RANDOM_SEED = 42

# ---------------------------------------------------------------
# Traffic simulator (SUMO)
# ---------------------------------------------------------------
SUMO_FOLDER = os.path.join(DATA_FOLDER, "sumo")
TRAINING_FOLDER = os.path.join(DATA_FOLDER, "training")
MODEL_FOLDER = os.path.join(DATA_FOLDER, "models")

SIM_SECONDS = 5400              # 1.5 hours of simulated traffic
SIM_START_CLOCK_MINUTES = 8 * 60  # the simulation starts at 8:00 am
SIGNAL_CYCLE_SECONDS = 60       # normal traffic-light cycle length

# How busy the roads are over time: (minute, share of the peak).
# Starts quiet, builds to a rush hour, then eases off.
TRAFFIC_PROFILE = [(0, 0.4), (15, 0.7), (30, 1.0), (60, 0.6)]
# Cars per hour at the peak, for every km of (one-way) road in the map.
PEAK_CARS_PER_HOUR_PER_ROAD_KM = 5
MIN_TRIP_METERS = 1000          # ignore very short trips

# ---------------------------------------------------------------
# Arrival-time (ETA) model
# ---------------------------------------------------------------
SNAPSHOT_EVERY_SECONDS = 30     # how often we "look at" every road
# How far ahead we predict, in seconds. Each recorded trip gives one
# training row per value, so the model learns that guesses further
# ahead are less certain.
LOOKAHEADS_SECONDS = [0, 60, 120, 240, 480]
LOW_QUANTILE = 0.1              # the "fast" end of the range
HIGH_QUANTILE = 0.9             # the "slow" end of the range
TRAIN_SEEDS = [1, 2]            # simulator runs used for training
TEST_SEED = 3                   # a separate run used only for testing
CALIBRATION_SEED = 5            # run used to calibrate whole-route ranges

# ---------------------------------------------------------------
# Green corridor
# ---------------------------------------------------------------
LEAD_SECONDS = 10       # open this early so the queue ahead can move off
YELLOW_SECONDS = 3      # safety yellow before forcing a change
MAX_GREEN_SECONDS = 60  # never hold one light longer than this
REPLAN_EVERY_SECONDS = 5  # re-predict and update windows this often
LIGHTS_PLANNED_AHEAD = 4  # plan windows for the next 4 lights only
CONFIDENCE = 0.9        # how sure each arrival range should be

# ---------------------------------------------------------------
# Emergencies (main.py)
# ---------------------------------------------------------------
SCENARIO_FILE = os.path.join(DATA_FOLDER, "scenario.json")
OUTPUT_FOLDER = os.path.join(PROJECT_FOLDER, "output")
DEMO_SEED = 21                  # simulator run used by main.py
PRIORITY_BY_KIND = {"cardiac": 1, "trauma": 2, "general": 3}   # 1 = most urgent
ON_SCENE_SECONDS = 180          # time spent with the patient before leaving
HANDOVER_SECONDS = 120          # time at the hospital before the ambulance is free
EXTRA_WAIT_PER_PATIENT_MIN = 5  # each patient we bring makes that hospital busier
SCENARIO_TIME_LIMIT = 2 * 3600  # stop the simulation at 10:00 am at the latest
