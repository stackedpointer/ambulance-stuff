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
RESULTS_FOLDER = os.path.join(PROJECT_FOLDER, "experiments", "results")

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

# ---------------------------------------------------------------
# Experiments
# ---------------------------------------------------------------
RANDOM_SEED = 42
NUMBER_OF_TEST_PAIRS = 200
