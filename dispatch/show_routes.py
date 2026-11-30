"""
Shows the routes ambulances take, two ways:
  route_summary()  -> text for the terminal: the roads taken, in order
  save_map()       -> a picture of the Noida map with every route drawn on it
"""

import os


def road_between(city, from_node, to_node):
    for road in city.roads_from(from_node):
        if road.to_id == to_node:
            return road
    return None


# Joins consecutive [name, meters] steps that have the same road name.
def join_same_names(steps):
    joined = []
    for name, meters in steps:
        if len(joined) > 0 and joined[-1][0] == name:
            joined[-1][1] = joined[-1][1] + meters
        else:
            joined.append([name, meters])
    return joined


# "Sector 15 Road 0.8 km -> Vishwakarma Road 1.4 km -> ..." plus the total km.
def route_summary(city, path):
    steps = []
    total = 0.0
    for index in range(len(path) - 1):
        road = road_between(city, path[index], path[index + 1])
        steps.append([road.name if road.name != "" else "small road", road.length_m])
        total = total + road.length_m
    steps = join_same_names(steps)

    # Leave out very short bits (turns, junction stubs), then join again.
    long_steps = []
    for name, meters in steps:
        if meters >= 150:
            long_steps.append([name, meters])
    if len(long_steps) == 0:
        long_steps = steps

    parts = []
    for name, meters in join_same_names(long_steps):
        parts.append("%s %.1f km" % (name, meters / 1000))
    return total / 1000, " -> ".join(parts)


# Draws one labelled marker (station, hospital or emergency) on the map.
def mark(axis, city, node, marker, color, text, size):
    point = city.intersections[node]
    axis.plot(point.lon, point.lat, marker, color=color, markersize=size, markeredgecolor="black", zorder=5)
    axis.annotate(text, (point.lon, point.lat), textcoords="offset points",
                  xytext=(8, 6), fontsize=13, weight="bold", zorder=6)


def save_map(city, scenario, legs, file_path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection

    figure, axis = plt.subplots(figsize=(11, 11))

    # Every road, thin and grey.
    lines = []
    for node in city.roads_out:
        a = city.intersections[node]
        for road in city.roads_out[node]:
            b = city.intersections[road.to_id]
            lines.append([(a.lon, a.lat), (b.lon, b.lat)])
    axis.add_collection(LineCollection(lines, colors="#d0d0d0", linewidths=0.4))

    # Each route: solid = to the scene, dashed = to the hospital.
    colors = ["#c0392b", "#2471a3", "#1e8449", "#b9770e", "#7d3c98", "#117a65"]
    names = []
    for ambulance_name, emergency_number, leg, path in legs:
        if ambulance_name not in names:
            names.append(ambulance_name)
        color = colors[names.index(ambulance_name) % len(colors)]
        xs = []
        ys = []
        for node in path:
            xs.append(city.intersections[node].lon)
            ys.append(city.intersections[node].lat)
        style = "-" if leg == "scene" else "--"
        label = "%s, emergency %d, to %s" % (ambulance_name, emergency_number, leg)
        axis.plot(xs, ys, style, color=color, linewidth=3.2, label=label)

    for name, node in scenario.stations:
        mark(axis, city, node, "s", "#5dade2", name.replace("Station ", "Stn "), 10)
    for hospital in scenario.hospitals:
        mark(axis, city, hospital.node, "P", "#e74c3c", hospital.name.split(",")[0], 13)
    for emergency in scenario.emergencies:
        mark(axis, city, emergency.node, "*", "#f4d03f", "%d: %s" % (emergency.number, emergency.kind), 17)

    # Zoom in on where things happen: every route, station, hospital and emergency.
    lats = []
    lons = []
    important = []
    for name, node in scenario.stations:
        important.append(node)
    for hospital in scenario.hospitals:
        important.append(hospital.node)
    for emergency in scenario.emergencies:
        important.append(emergency.node)
    for ambulance_name, emergency_number, leg, path in legs:
        important.extend(path)
    for node in important:
        lats.append(city.intersections[node].lat)
        lons.append(city.intersections[node].lon)
    axis.set_xlim(min(lons) - 0.004, max(lons) + 0.012)
    axis.set_ylim(min(lats) - 0.004, max(lats) + 0.004)
    axis.set_aspect(1 / 0.878)   # 1 degree of longitude is ~0.878 degrees of latitude here
    axis.set_xticks([])
    axis.set_yticks([])
    axis.set_title("Ambulance routes: solid = to scene, dashed = to hospital\n"
                   "squares = stations, crosses = hospitals, stars = emergencies", fontsize=14)
    axis.legend(loc="upper left", fontsize=9)
    figure.tight_layout()
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    figure.savefig(file_path, dpi=110)
    plt.close(figure)
