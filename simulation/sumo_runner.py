"""
Starts and stops the SUMO simulator from Python.

We use "libsumo", which runs SUMO inside Python (fast). It has the same
commands as SUMO's usual "traci" remote-control library.
"""

import random

import libsumo as sumo

LIGHT_OFFSET_SEED = 12345   # fixed, so every run has the same signal plan


# extra_options: more SUMO command-line options, e.g. ["--tripinfo-output", "file.xml"]
def start_simulation(net_file, trips_file, seed, extra_options=None):
    options = [
        "sumo",
        "--net-file", net_file,
        "--route-files", trips_file,
        "--seed", str(seed),
        "--step-length", "1",
        "--time-to-teleport", "120",   # cars stuck 2 min are moved on
        "--ignore-route-errors", "true",
        "--no-step-log", "true",
        "--no-warnings", "true",
    ]
    if extra_options is not None:
        options = options + extra_options
    sumo.start(options)
    give_lights_random_offsets()


# Without this, every light in the city switches at the same moment, which
# is unrealistic (on the grid it even makes cars hit a red at every block).
# Real cities' lights are mostly not coordinated, so each light starts at a
# random point in its cycle.
def give_lights_random_offsets():
    rng = random.Random(LIGHT_OFFSET_SEED)
    for light in sorted(sumo.trafficlight.getIDList()):
        phases = sumo.trafficlight.getAllProgramLogics(light)[0].phases
        cycle = 0
        for phase in phases:
            cycle = cycle + phase.duration
        offset = rng.uniform(0, cycle)

        # Find which phase we land in, and how much of it is left.
        index = 0
        while offset >= phases[index].duration:
            offset = offset - phases[index].duration
            index = index + 1
        sumo.trafficlight.setPhase(light, index)
        sumo.trafficlight.setPhaseDuration(light, phases[index].duration - offset)


def stop_simulation():
    sumo.close()


def is_normal_road(edge):
    # SUMO also has tiny "internal" edges inside junctions; their names start with ":".
    return edge != "" and not edge.startswith(":")
