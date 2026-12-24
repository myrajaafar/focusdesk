"""Two-layer rule engine and decision function for FocusDesk.

Layer 1 derives *activities* from the schedule and presence.
Layer 2 derives *situations* from measurements and layer-1 activities.
decide() maps activities + situations to an adaptation decision.

Everything in this module is pure and deterministic so it can be unit
tested without Streamlit, MQTT or a database.
"""

DEFAULT_THRESHOLDS = {
    "noise": 65.0,            # dB: noise alert threshold (learnable)
    "focus_overrun": 45.0,    # minutes: focus overrun / break prompt (learnable)
    "dark": 200.0,            # lux: below this the desk is "dark"
    "presence": 1,            # persons: at least this many means "occupied"
    "noise_rise": 5.0,        # dB: rise over the trend window counts as "rising"
}

BOUNDS = {
    "noise": (40.0, 90.0),
    "focus_overrun": (20.0, 120.0),
    "dark": (50.0, 600.0),
    "presence": (0, 10),
    "noise_rise": (1.0, 30.0),
}

ACTIVITIES = ("FocusActive", "MeetingActive", "SlotFree", "DeskEmpty")

SITUATIONS = (
    "Dark",
    "Noisy",
    "NoisyDuringFocus",
    "NoisyDuringMeeting",
    "FocusOverrun",
    "RisingNoise",
    "PlannedButEmpty",
)


def layer1(ctx, th):
    """Derive activities from the planned schedule and presence."""
    acts = []
    presence = ctx.get("presence")
    planned = ctx.get("planned")

    # Presence-dependent activities need a live presence reading.
    if presence is None:
        return acts

    if presence < th["presence"]:
        acts.append("DeskEmpty")
        return acts

    if planned == "Focus":
        acts.append("FocusActive")
    elif planned == "Meeting":
        acts.append("MeetingActive")
    else:  # "Break", "Free" or no block at all
        acts.append("SlotFree")
    return acts


def layer2(ctx, acts, th):
    """Derive situations from measurements and the layer-1 activities."""
    sits = []
    noise = ctx.get("noise")
    lux = ctx.get("lux")
    presence = ctx.get("presence")
    trend = ctx.get("trend_noise")
    occupied = presence is not None and presence >= th["presence"]

    if noise is not None and noise > th["noise"]:
        sits.append("Noisy")
        if "FocusActive" in acts:
            sits.append("NoisyDuringFocus")
        if "MeetingActive" in acts:
            sits.append("NoisyDuringMeeting")

    if lux is not None and lux < th["dark"] and occupied:
        sits.append("Dark")

    if "FocusActive" in acts and ctx.get("session_min", 0) > th["focus_overrun"]:
        sits.append("FocusOverrun")

    if trend is not None and trend > th["noise_rise"]:
        sits.append("RisingNoise")

    if "DeskEmpty" in acts and ctx.get("planned") in ("Focus", "Meeting"):
        sits.append("PlannedButEmpty")

    return sits


def decide(acts, sits, override=None):
    """Map activities and situations to an adaptation decision.

    Returns {"mode", "dnd", "lamp", "alerts"} where each alert is
    {"message": str, "critical": bool}.
    The override layer is applied last: a forced value always wins.
    """
    a = {"mode": "Idle", "dnd": False, "lamp": "Auto", "alerts": []}

    if "DeskEmpty" in acts:
        # Energy saving: everything off while the desk is empty.
        a.update(mode="Off", lamp="Off")
        if "PlannedButEmpty" in sits:
            a["alerts"].append({
                "message": "Desk empty during a planned session - session cancelled?",
                "critical": True,
            })
    else:
        if "MeetingActive" in acts:
            a["mode"] = "Meeting"
            a["dnd"] = True
        elif "FocusActive" in acts:
            a["mode"] = "DeepWork"
            a["dnd"] = True
        elif "SlotFree" in acts:
            a["mode"] = "Break"
            a["dnd"] = False

        if "Dark" in sits:
            a["lamp"] = "On"

        if "FocusOverrun" in sits:
            a["alerts"].append({
                "message": "Focus session over the limit - take a break",
                "critical": True,
            })
        if "NoisyDuringMeeting" in sits:
            a["alerts"].append({
                "message": "Noise during meeting - please keep it quiet",
                "critical": True,
            })
        if "NoisyDuringFocus" in sits:
            a["alerts"].append({
                "message": "Noise is high - consider earbuds or a relocation",
                "critical": False,
            })
        elif "Noisy" in sits:
            a["alerts"].append({
                "message": "Noise level is above the alert threshold",
                "critical": False,
            })
        if "RisingNoise" in sits:
            a["alerts"].append({
                "message": "Noise is rising quickly",
                "critical": False,
            })

    # Override layer: the user keeps the last word.
    if override:
        if override.get("dnd") is not None:
            a["dnd"] = bool(override["dnd"])
        if override.get("lamp") in ("On", "Off", "Auto"):
            a["lamp"] = override["lamp"]
        if override.get("mode") in ("DeepWork", "Meeting", "Break", "Idle", "Off"):
            a["mode"] = override["mode"]

    return a


class AlertManager:
    """Displays alerts, defers non-critical ones while DND is on,
    releases them when DND lifts, and prevents duplicates."""

    def __init__(self):
        self._pending = []

    def update(self, alerts, dnd):
        """Return the alerts to display right now."""
        visible = []
        seen = set()

        if not dnd:
            # DND just lifted: release everything that was deferred.
            visible.extend(self._pending)
            self._pending = []
            seen.update(a["message"] for a in visible)

        for a in alerts:
            msg = a["message"]
            if msg in seen:
                continue
            seen.add(msg)
            if a["critical"] or not dnd:
                visible.append(a)
            elif not any(p["message"] == msg for p in self._pending):
                self._pending.append(a)

        return visible

    @property
    def pending(self):
        return list(self._pending)
