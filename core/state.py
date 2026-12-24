"""Application runtime for FocusDesk.

`get_app()` returns a single shared App instance (cached by Streamlit)
that owns the context manager, the rule pipeline, alert deferral,
overrides, learned thresholds and persistence.

This module is only imported by the UI pages; the core logic in
core/ and data/ stays free of Streamlit so it can be tested directly.
"""

import streamlit as st

from core import learning, ml_engine, rules
from core.context_manager import ContextManager
from core.mqtt_bridge import MqttBridge
from data import database as db


class App:
    def __init__(self):
        from pathlib import Path
        self.root_dir = Path(__file__).resolve().parent.parent
        db.init_db()
        self.mqtt = MqttBridge()
        self.mqtt.start()
        self.ctx_mgr = ContextManager(mqtt_bridge=self.mqtt)
        self.alert_center = rules.AlertManager()
        self.thresholds = {
            k: db.get_threshold(k, v) for k, v in rules.DEFAULT_THRESHOLDS.items()
        }
        self.overrides = {"dnd": None, "lamp": None, "mode": None}
        self.model = ml_engine.load()
        self.alpha = learning.ALPHA

        self.last_ctx = None
        self.last_activities = []
        self.last_situations = []
        self.last_decision = None
        self.last_alerts = []
        self._last_logged = set()

    # -- main loop ---------------------------------------------------
    def tick(self, dt_sec=1.0):
        ctx = self.ctx_mgr.tick(dt_sec)
        acts = rules.layer1(ctx, self.thresholds)
        sits = rules.layer2(ctx, acts, self.thresholds)
        decision = rules.decide(acts, sits, self.overrides)
        visible = self.alert_center.update(decision["alerts"], decision["dnd"])

        self.last_ctx = ctx
        self.last_activities = acts
        self.last_situations = sits
        self.last_decision = decision
        self.last_alerts = visible

        db.add_history(ctx, decision)

        # Log only alerts that just appeared (not every tick they persist).
        current = {a["message"] for a in visible}
        for a in visible:
            if a["message"] not in self._last_logged:
                db.add_alert(a["message"], a["critical"])
        self._last_logged = current

        if ctx.get("source") == "mqtt":
            self.mqtt.publish_state(ctx, decision)
        return ctx, acts, sits, decision, visible

    # -- actions -----------------------------------------------------
    def set_threshold(self, kind, value):
        lo, hi = rules.BOUNDS[kind]
        value = max(lo, min(hi, float(value)))
        self.thresholds[kind] = value
        db.set_threshold(kind, value)
        db.log_event(f"threshold:{kind}", str(value))
        return value

    def reset_thresholds(self):
        for k, v in rules.DEFAULT_THRESHOLDS.items():
            self.set_threshold(k, v)

    def apply_override(self, kind, value):
        """kind: dnd (True/False/None), lamp ('On'/'Off'/'Auto'/None),
        mode (state name or None). None clears the override."""
        self.overrides[kind] = value
        db.add_override(kind, "auto" if value is None else value)

    # -- preference learning (S7) ------------------------------------
    def _learn(self, kind, action, value):
        new = learning.learn(kind, action, value, self.thresholds[kind], alpha=self.alpha)
        if new is None:
            return None
        self.set_threshold(kind, new)
        db.log_event("learning", f"{kind} <- {action} (value={value}) -> {new}")
        return new

    def dismiss_noise_alert(self):
        noise = (self.last_ctx or {}).get("noise")
        return self._learn("noise", "dismiss_noise_alert", noise)

    def ask_noise_alerts(self):
        noise = (self.last_ctx or {}).get("noise")
        return self._learn("noise", "enable_noise_alerts", noise)

    def dismiss_break_prompt(self):
        session = (self.last_ctx or {}).get("session_min", 0.0)
        return self._learn("focus_overrun", "dismiss_break_prompt", session)

    def start_break(self):
        session = (self.last_ctx or {}).get("session_min", 0.0)
        new = self._learn("focus_overrun", "start_break_early", session)
        self.ctx_mgr.sim.session_min = 0.0
        return new

    # -- lifecycle ---------------------------------------------------
    def shutdown(self):
        self.mqtt.stop()


@st.cache_resource
def get_app():
    return App()
