"""
GreenCorridor: decides WHEN each light should be green, and switches it in SUMO.

When: from LEAD seconds before the earliest likely arrival (low end of
the calibrated range) to the latest likely arrival (high end). Sure ->
short green. Unsure -> longer green. Never longer than MAX_GREEN.

How, for each light on an ambulance's route:
    waiting -> yellow (3 s) -> held green -> back to normal
  yellow : directions that must stop get a 3 s yellow (safety).
  held   : the light stays on the normal green phase that serves the
           ambulance's road (the opposite direction keeps moving too).
  normal : once the ambulance has passed (or the window ended, or MAX_GREEN
           was reached) the light goes to yellow and gives the next green
           to the side that was made to wait.

Two ambulances, one light: the more urgent emergency (lower priority
number) gets it, unless the light is already changing for the other one.
"""

import libsumo as sumo

import config


# Simulation second -> clock time, e.g. 1830 -> "8:30:30".
def clock(second):
    total = int(config.SIM_START_CLOCK_MINUTES * 60 + second)
    return "%d:%02d:%02d" % (total // 3600, (total % 3600) // 60, total % 60)


# Green window (start, end) for an arrival expected between low and high seconds from now.
def plan_window(now, low, high):
    start = now + low - config.LEAD_SECONDS
    end = now + high
    if end - start > config.MAX_GREEN_SECONDS:
        start = end - config.MAX_GREEN_SECONDS   # keep the end, open later
    return start, end


def edge_of_lane(lane_id):
    # Lane "e_12_34_0" belongs to edge "e_12_34".
    return lane_id.rsplit("_", 1)[0]


# Index of the normal phase that gives every link from incoming_edge a green.
def phase_serving(tls, incoming_edge):
    my_links = []
    links = sumo.trafficlight.getControlledLinks(tls)
    for index in range(len(links)):
        for in_lane, out_lane, via in links[index]:
            if edge_of_lane(in_lane) == incoming_edge:
                my_links.append(index)
    if len(my_links) == 0:
        return None

    phases = sumo.trafficlight.getAllProgramLogics(tls)[0].phases
    for phase_index in range(len(phases)):
        all_green = True
        for link in my_links:
            if phases[phase_index].state[link] not in "Gg":
                all_green = False
        if all_green:
            return phase_index
    return None


# Turns every link that is green now but red in target_state into yellow.
def yellow_towards(current_state, target_state):
    result = ""
    for index in range(len(current_state)):
        if current_state[index] in "Gg" and target_state[index] == "r":
            result = result + "y"
        else:
            result = result + current_state[index]
    return result


class GreenCorridor:
    def __init__(self):
        self.plans = {}     # light id -> plan dict
        self.events = []    # text lines for the terminal log

    # Create or update the plan for one light.
    def set_window(self, light, ambulance, priority, incoming_edge, start, end, now, label):
        if light in self.plans:
            plan = self.plans[light]
            if plan["ambulance"] != ambulance:
                if plan["state"] != "waiting" or priority >= plan["priority"]:
                    return   # the other ambulance keeps this light
                self.events.append("%s  PRIORITY light on %s: %s (P%d) goes before %s (P%d)"
                                   % (clock(now), label, ambulance, priority,
                                      plan["ambulance"], plan["priority"]))
                del self.plans[light]
            else:
                if plan["state"] == "waiting":
                    plan["start"] = start
                plan["end"] = end
                return

        phase = phase_serving(light, incoming_edge)
        if phase is None:
            return
        phases = sumo.trafficlight.getAllProgramLogics(light)[0].phases
        self.plans[light] = {
            "ambulance": ambulance, "priority": priority, "label": label,
            "phase": phase, "green_state": phases[phase].state, "phase_count": len(phases),
            "start": start, "end": end, "state": "waiting", "since": now,
        }

    # The ambulance has driven through this light.
    def ambulance_passed(self, light, ambulance, now):
        if light in self.plans and self.plans[light]["ambulance"] == ambulance:
            self.release(light, now)

    def release(self, light, now):
        plan = self.plans.pop(light)
        if plan["state"] == "waiting":
            return
        self.events.append("%s  normal   light on %s (held %d s)" % (clock(now), plan["label"], now - plan["since"]))
        # Back to the normal program, at the yellow right after the held
        # phase, so the side that waited gets the next green.
        sumo.trafficlight.setProgram(light, "0")
        sumo.trafficlight.setPhase(light, (plan["phase"] + 1) % plan["phase_count"])

    # Call once per simulation step.
    def update(self, now):
        for light in list(self.plans.keys()):
            plan = self.plans[light]
            if plan["state"] == "waiting":
                if now > plan["end"]:
                    del self.plans[light]        # window already over
                elif now >= plan["start"] - config.YELLOW_SECONDS:
                    current = sumo.trafficlight.getRedYellowGreenState(light)
                    sumo.trafficlight.setRedYellowGreenState(light, yellow_towards(current, plan["green_state"]))
                    plan["state"] = "yellow"
                    plan["since"] = now
                    self.events.append("%s  YELLOW   light on %s -> green for %s %s to %s"
                                       % (clock(now), plan["label"], plan["ambulance"],
                                          clock(plan["start"]), clock(plan["end"])))
            elif plan["state"] == "yellow":
                if now >= plan["since"] + config.YELLOW_SECONDS:
                    sumo.trafficlight.setRedYellowGreenState(light, plan["green_state"])
                    plan["state"] = "held"
            elif now > plan["end"] or now - plan["since"] > config.MAX_GREEN_SECONDS:
                self.release(light, now)
