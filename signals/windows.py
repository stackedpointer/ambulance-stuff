"""
Green windows: WHEN each traffic light on the route should be green.

Input: for each signal ahead, the predicted time until the ambulance
gets there (a middle guess, and a calibrated low-high range).

Three ways to do it:
  "none"  - no help: lights run normally.
  "fixed" - what most systems (and our v1) do: open LEAD seconds before
            the middle guess, close CLEAR seconds after it. Same margins
            whether we are sure or not.
  "ours"  - open LEAD seconds before the EARLIEST likely arrival (low end
            of the range), close at the LATEST likely arrival (high end).
            Sure -> short window. Unsure -> longer window.

LEAD lets the queue of cars in front of the ambulance start moving
before it arrives. No window may be longer than MAX_GREEN.
"""

import config


def plan_window(mode, now, mid, low, high):
    if mode == "fixed":
        start = now + mid - config.LEAD_SECONDS
        end = now + mid + config.CLEAR_SECONDS
    else:
        start = now + low - config.LEAD_SECONDS
        end = now + high

    # Never hold a light longer than MAX_GREEN: keep the end (when the
    # ambulance could still be arriving) and open later instead.
    if end - start > config.MAX_GREEN_SECONDS:
        start = end - config.MAX_GREEN_SECONDS
    return start, end
