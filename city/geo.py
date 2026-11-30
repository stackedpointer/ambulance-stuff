"""
Small helpers for distances on the Earth.
"""

import math

EARTH_RADIUS_METERS = 6371000


# Straight-line distance in meters between two (lat, lon) points.
# Uses the haversine formula, which is accurate for city distances.
def distance_meters(lat1, lon1, lat2, lon2):
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    change_lat = math.radians(lat2 - lat1)
    change_lon = math.radians(lon2 - lon1)

    a = math.sin(change_lat / 2) ** 2
    a = a + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(change_lon / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))
    return EARTH_RADIUS_METERS * c


# Turns (lat, lon) into flat (x, y) meters around an origin point.
# Inside one city the Earth is almost flat, so this is good enough
# for finding the nearest intersection.
def to_flat_xy(lat, lon, origin_lat, origin_lon):
    meters_per_degree_lat = 110540
    meters_per_degree_lon = 111320 * math.cos(math.radians(origin_lat))
    x = (lon - origin_lon) * meters_per_degree_lon
    y = (lat - origin_lat) * meters_per_degree_lat
    return x, y
