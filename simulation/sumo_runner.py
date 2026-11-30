"""
Starts and stops the SUMO simulator from Python.

We use "libsumo", which runs SUMO inside Python (fast). It has the same
commands as SUMO's usual "traci" remote-control library.
"""

import libsumo as sumo


def start_simulation(net_file, trips_file, seed):
    sumo.start([
        "sumo",
        "--net-file", net_file,
        "--route-files", trips_file,
        "--seed", str(seed),
        "--step-length", "1",
        "--time-to-teleport", "120",   # cars stuck 2 min are moved on
        "--ignore-route-errors", "true",
        "--no-step-log", "true",
        "--no-warnings", "true",
    ])


def stop_simulation():
    sumo.close()


def is_normal_road(edge):
    # SUMO also has tiny "internal" edges inside junctions; their names start with ":".
    return edge != "" and not edge.startswith(":")
