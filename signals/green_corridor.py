"""
GreenCorridor: actually switches the traffic lights in SUMO.

For each light on an ambulance's route it keeps a plan:
    waiting -> yellow (3 s) -> held green -> released

  waiting : nothing happens yet.
  yellow  : directions that must stop get a 3 s yellow (safety).
  held    : the light stays on the green phase that serves the
            ambulance's road (the opposite direction keeps moving too).
  released: when the ambulance has passed, or the window ended, or
            MAX_GREEN was reached. The light then goes to yellow and
            gives the next green to the side that was made to wait.

It also adds up how many seconds lights were held, as a simple
measure of the cost to everyone else.
"""

import libsumo as sumo

import config


def edge_of_lane(lane_id):
    # Lane "e_12_34_0" belongs to edge "e_12_34".
    return lane_id.rsplit("_", 1)[0]


# Index of the normal green phase that gives every link from incoming_edge
# a green. Returns None if there isn't one.
def phase_serving(tls, incoming_edge):
    my_links = []
    links = sumo.trafficlight.getControlledLinks(tls)
    for index in range(len(links)):
        for in_lane, out_lane, via in links[index]:
            if edge_of_lane(in_lane) == incoming_edge:
                my_links.append(index)

    phases = sumo.trafficlight.getAllProgramLogics(tls)[0].phases
    for phase_index in range(len(phases)):
        state = phases[phase_index].state
        all_green = True
        for link in my_links:
            if state[link] not in "Gg":
                all_green = False
        if all_green and len(my_links) > 0:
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


# Simulation second -> clock time, e.g. 1830 -> "8:30:30".
def clock(second):
    total = int(config.SIM_START_CLOCK_MINUTES * 60 + second)
    hours = total // 3600
    minutes = (total % 3600) // 60
    seconds = total % 60
    return "%d:%02d:%02d" % (hours, minutes, seconds)


class GreenCorridor:
    def __init__(self):
        self.plans = {}            # tls id -> plan dict
        self.held_seconds = 0.0    # total seconds lights were held (cost to others)
        self.windows_used = 0
        self.events = []           # short text log, printed by the terminal demo

    # Create or update the plan for one light.
    # label: a readable name for the light (e.g. the road leading to it).
    def set_window(self, tls, ambulance, incoming_edge, start, end, now, label=None):
        if tls in self.plans:
            plan = self.plans[tls]
            if plan["ambulance"] != ambulance:
                return  # another ambulance has this light (week 4 handles clashes)
            if plan["state"] == "waiting":
                plan["start"] = start
            plan["end"] = end
            return

        phase = phase_serving(tls, incoming_edge)
        if phase is None:
            return
        phases = sumo.trafficlight.getAllProgramLogics(tls)[0].phases
        self.plans[tls] = {
            "ambulance": ambulance,
            "phase": phase,
            "green_state": phases[phase].state,
            "phase_count": len(phases),
            "start": start,
            "end": end,
            "state": "waiting",
            "since": now,
            "label": label if label else tls,
        }

    # The ambulance has driven through this light.
    def ambulance_passed(self, tls, now):
        if tls in self.plans:
            self.release(tls, now)

    def release(self, tls, now):
        plan = self.plans[tls]
        if plan["state"] in ["yellow", "held"]:
            self.held_seconds = self.held_seconds + (now - plan["since"])
            self.events.append("%s  normal  light on %s (held %d s)"
                               % (clock(now), plan["label"], now - plan["since"]))
            self.windows_used = self.windows_used + 1
            # Back to the normal program, at the yellow right after the held
            # phase, so the waiting side gets the next green.
            sumo.trafficlight.setProgram(tls, "0")
            sumo.trafficlight.setPhase(tls, (plan["phase"] + 1) % plan["phase_count"])
        del self.plans[tls]

    # Call once per simulation step.
    def update(self, now):
        for tls in list(self.plans.keys()):
            plan = self.plans[tls]
            green_state = plan["green_state"]

            if plan["state"] == "waiting":
                if now > plan["end"]:
                    del self.plans[tls]          # window already over; nothing to do
                elif now >= plan["start"] - config.YELLOW_SECONDS:
                    current = sumo.trafficlight.getRedYellowGreenState(tls)
                    sumo.trafficlight.setRedYellowGreenState(tls, yellow_towards(current, green_state))
                    plan["state"] = "yellow"
                    plan["since"] = now
                    self.events.append("%s  YELLOW  light on %s -> green for %s %s to %s"
                                       % (clock(now), plan["label"], plan["ambulance"],
                                          clock(plan["start"]), clock(plan["end"])))

            elif plan["state"] == "yellow":
                if now >= plan["since"] + config.YELLOW_SECONDS:
                    sumo.trafficlight.setRedYellowGreenState(tls, green_state)
                    plan["state"] = "held"

            elif plan["state"] == "held":
                if now > plan["end"] or now - plan["since"] > config.MAX_GREEN_SECONDS:
                    self.release(tls, now)
