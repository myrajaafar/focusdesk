"""Context acquisition for FocusDesk.

Two acquisition modes share one context shape:

* internal -- a built-in simulator (random-walk sensors, scripted scenarios)
* mqtt     -- readings arriving from a broker (see core.mqtt_bridge)

The context dict produced by tick() is what the rule engine consumes:

    {
      "clock": datetime, "planned": str|None, "planned_label": str|None,
      "next_block_min": float, "noise": float|None, "lux": float|None,
      "presence": int|None, "session_min": float, "trend_noise": float|None,
      "source": "internal"|"mqtt", "silent": [sensor names without a reading]
    }

A sensor whose value is missing (fault, or MQTT silence) yields None so
that dependent rules simply do not fire instead of reasoning on stale data.
"""

import json
import os
import random
from collections import deque
from datetime import datetime, timedelta

PLANNING_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "planning.json")

SCENARIOS = {
    "normal":         {"noise": (40, 55), "lux": (350, 500), "presence": 4},
    "noisy":          {"noise": (72, 88), "lux": (350, 500), "presence": 4},
    "dark":           {"noise": (40, 55), "lux": (60, 150),  "presence": 4},
    "empty":          {"noise": (30, 40), "lux": (50, 400),  "presence": 0},
    "focus_overrun":  {"noise": (40, 55), "lux": (350, 500), "presence": 4, "session": 52},
    "meeting":        {"noise": (68, 80), "lux": (350, 500), "presence": 6,
                       "clock": (11, 45)},   # Wednesday 11:45 = team meeting
}


def load_planning(path=PLANNING_FILE):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _hhmm(s):
    h, m = s.split(":")
    return int(h), int(m)


def planned_block(clock, planning):
    """Return the block active at `clock`, or None."""
    wd, (hh, mm) = clock.weekday(), (clock.hour, clock.minute)
    for b in planning:
        if wd not in b["days"]:
            continue
        sh, sm = _hhmm(b["start"])
        eh, em = _hhmm(b["end"])
        if (sh, sm) <= (hh, mm) < (eh, em):
            return b
    return None


def next_block_minutes(clock, planning):
    """Minutes until the next schedule boundary (end of current block or
    start of the next one), capped at 240."""
    best = None
    wd = clock.weekday()
    for b in planning:
        if wd not in b["days"]:
            continue
        sh, sm = _hhmm(b["start"])
        eh, em = _hhmm(b["end"])
        for hh, mm in ((sh, sm), (eh, em)):
            boundary = clock.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if boundary > clock:
                delta = (boundary - clock).total_seconds() / 60.0
                if best is None or delta < best:
                    best = delta
    if best is None:
        return 240.0
    return round(min(best, 240.0), 1)


class Simulator:
    """Internal context source: simulated clock and random-walk sensors."""

    TREND_WINDOW = 10  # samples kept for the noise trend

    def __init__(self, planning=None, seed=None, start=None):
        self.planning = planning if planning is not None else load_planning()
        self.rng = random.Random(seed)
        # Simulated clock starts on a Monday at 09:00 (inside a focus block).
        self.clock = start or datetime(2027, 1, 4, 9, 0)
        self.speed = 1            # simulated seconds per real second
        self.scenario = "normal"
        self.noise = 45.0
        self.lux = 400.0
        self.presence = 4
        self.session_min = 0.0
        self.faults = set()       # sensors currently faulted
        self.manual = {}          # slider overrides: sensor -> value
        self._noise_hist = deque(maxlen=self.TREND_WINDOW)
        self._last_planned = None

    # -- helpers -----------------------------------------------------
    def _walk(self, value, target_range, step):
        lo, hi = target_range
        target = (lo + hi) / 2.0
        value += (target - value) * 0.1 + self.rng.uniform(-step, step)
        return max(lo, min(hi, value))

    def set_scenario(self, name):
        if name not in SCENARIOS:
            raise ValueError(f"unknown scenario: {name}")
        self.scenario = name
        spec = SCENARIOS[name]
        if "session" in spec:
            self.session_min = float(spec["session"])
        if "clock" in spec:
            hh, mm = spec["clock"]
            # move to the next Wednesday (meeting day) at the given time
            target_wd = 2
            days_ahead = (target_wd - self.clock.weekday()) % 7
            self.clock = (self.clock + timedelta(days=days_ahead)).replace(
                hour=hh, minute=mm, second=0, microsecond=0)

    # -- main loop ---------------------------------------------------
    def tick(self, dt_sec=1.0):
        spec = SCENARIOS[self.scenario]

        # Clock: simulated time advances at the configured speed.
        self.clock += timedelta(seconds=dt_sec * self.speed)

        # Sensors: random walk toward the scenario's target range.
        if "noise" in spec:
            self.noise = round(self._walk(self.noise, spec["noise"], 1.5), 1)
        if "lux" in spec:
            self.lux = round(self._walk(self.lux, spec["lux"], 10.0), 0)
        if "presence" in spec:
            # presence is scripted, but allow manual override to wobble it
            self.presence = spec["presence"]

        # Session timer: runs while the desk is occupied, resets when empty.
        if self.presence and self.presence > 0:
            self.session_min += dt_sec * self.speed / 60.0
        else:
            self.session_min = 0.0

        # Reset the session when the planned block changes.
        block = planned_block(self.clock, self.planning)
        key = (block["start"], block["type"]) if block else None
        if key != self._last_planned:
            if self._last_planned is not None:
                self.session_min = 0.0
            self._last_planned = key

        self._noise_hist.append(self.noise)

    def trend_noise(self):
        if len(self._noise_hist) < 2:
            return None
        return round(self._noise_hist[-1] - self._noise_hist[0], 1)

    def context(self):
        block = planned_block(self.clock, self.planning)

        def value(name, v):
            if name in self.faults:
                return None
            return self.manual.get(name, v)

        return {
            "clock": self.clock,
            "planned": block["type"] if block else None,
            "planned_label": block["label"] if block else None,
            "next_block_min": next_block_minutes(self.clock, self.planning),
            "noise": value("noise", self.noise),
            "lux": value("lux", self.lux),
            "presence": int(value("presence", self.presence)),
            "session_min": round(self.session_min, 1),
            "trend_noise": self.trend_noise(),
            "source": "internal",
            "silent": sorted(self.faults),
        }


class ContextManager:
    """Combines the internal simulator with an optional MQTT source."""

    def __init__(self, planning=None, seed=None, mqtt_bridge=None, silence_s=15.0):
        self.sim = Simulator(planning=planning, seed=seed)
        self.mqtt = mqtt_bridge
        self.mode = "internal"     # "internal" | "mqtt"
        self.silence_s = silence_s
        self._session_before = 0.0

    def tick(self, dt_sec=1.0):
        self.sim.tick(dt_sec)
        ctx = self.sim.context()

        if self.mode == "mqtt" and self.mqtt is not None and self.mqtt.connected:
            ctx["source"] = "mqtt"
            ctx["silent"] = []
            for name in ("noise", "lux", "presence"):
                v = self.mqtt.latest(name, self.silence_s)
                if v is None:
                    ctx[name] = None
                    ctx["silent"].append(name)
                else:
                    ctx[name] = v
            ctx["silent"].sort()
        return ctx
