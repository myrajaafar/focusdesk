"""FocusDesk dashboard: live context, decisions, alerts and controls."""

import streamlit as st

from core.context_manager import SCENARIOS
from core.state import get_app

MODE_ICONS = {
    "DeepWork": "🧠 Deep work",
    "Meeting": "🤝 Meeting",
    "Break": "☕ Break",
    "Idle": "😴 Idle",
    "Off": "⚡ Off (energy saving)",
}

SENSORS = {
    "noise": {"label": "Noise", "unit": "dB", "range": (30.0, 100.0), "step": 0.5, "default": 45.0},
    "lux": {"label": "Luminosity", "unit": "lux", "range": (0.0, 800.0), "step": 5.0, "default": 400.0},
    "presence": {"label": "Presence", "unit": "persons", "range": (0, 10), "step": 1, "default": 4},
}


def _callbacks(app):
    def on_scenario():
        try:
            app.ctx_mgr.sim.set_scenario(st.session_state["fd_scenario"])
        except ValueError:
            pass

    def on_speed():
        app.ctx_mgr.sim.speed = int(st.session_state["fd_speed"].lstrip("x"))

    def on_source():
        app.ctx_mgr.mode = st.session_state["fd_source"]

    def on_dnd():
        app.apply_override("dnd", {"Auto": None, "Force ON": True,
                                   "Force OFF": False}[st.session_state["fd_dnd"]])

    def on_lamp():
        app.apply_override("lamp", {"Auto": None, "On": "On", "Off": "Off"}[st.session_state["fd_lamp"]])

    def on_mode():
        v = st.session_state["fd_mode"]
        app.apply_override("mode", None if v == "Auto" else v)

    return {"scenario": on_scenario, "speed": on_speed, "source": on_source,
            "dnd": on_dnd, "lamp": on_lamp, "mode": on_mode}


def page():
    app = get_app()
    cb = _callbacks(app)

    st.title("🏠 FocusDesk dashboard")

    # ---------------------------------------------------- controls row
    c1, c2, c3, c4 = st.columns([2, 1, 1.5, 2])
    with c1:
        st.selectbox("Demo scenario", list(SCENARIOS), key="fd_scenario",
                     on_change=cb["scenario"])
    with c2:
        st.selectbox("Clock speed", ["x1", "x60", "x600"], key="fd_speed",
                     on_change=cb["speed"])
    with c3:
        st.selectbox("Context source", ["internal", "mqtt"], key="fd_source",
                     on_change=cb["source"],
                     help="mqtt = readings from Mosquitto (python sensor_publisher.py)")
    with c4:
        badge = "🟢 MQTT connected" if app.mqtt.connected else (
            "🟠 broker offline - internal mode" if st.session_state.get("fd_source") == "mqtt"
            else "🔵 internal simulator")
        st.markdown(f"**Source:** {badge}")

    # --------------------------------------------- manual sensor sliders
    with st.expander("🔧 Manual sensor overrides (what-if demo)"):
        cols = st.columns(len(SENSORS))
        for col, (name, spec) in zip(cols, SENSORS.items()):
            with col:
                use = st.checkbox(f"override {spec['label']}", key=f"fd_ovr_{name}")
                st.slider(spec["label"] + f" ({spec['unit']})",
                          spec["range"][0], spec["range"][1],
                          spec["default"], step=spec["step"],
                          key=f"fd_val_{name}", disabled=not use)

    # --------------------------------------------------- decision overrides
    st.subheader("Manual overrides - the user keeps the last word")
    o1, o2, o3 = st.columns(3)
    with o1:
        st.radio("Do not disturb", ["Auto", "Force ON", "Force OFF"], key="fd_dnd",
                 horizontal=True, on_change=cb["dnd"])
    with o2:
        st.radio("Lamp", ["Auto", "On", "Off"], key="fd_lamp",
                 horizontal=True, on_change=cb["lamp"])
    with o3:
        st.radio("Mode", ["Auto", "DeepWork", "Meeting", "Break", "Idle", "Off"],
                 key="fd_mode", horizontal=True, on_change=cb["mode"])

    # ------------------------------------------------------ live section
    @st.fragment(run_every=1.0)
    def live():
        # apply manual sensor overrides
        for name in SENSORS:
            if st.session_state.get(f"fd_ovr_{name}"):
                app.ctx_mgr.sim.manual[name] = st.session_state[f"fd_val_{name}"]
            else:
                app.ctx_mgr.sim.manual.pop(name, None)

        ctx, acts, sits, dec, visible = app.tick()

        # -- context cards
        silent = set(ctx["silent"])
        k1, k2, k3, k4, k5, k6 = st.columns(6)
        noise_silent = "noise" in silent
        trend = ctx["trend_noise"]
        k1.metric("Noise (dB)",
                  "silent" if noise_silent else f"{ctx['noise']}",
                  delta=None if (noise_silent or trend is None) else f"{trend}",
                  delta_color="inverse",
                  help="sensor silent: dependent rules are not firing" if noise_silent else None)
        k2.metric("Light (lux)", "silent" if "lux" in silent else f"{ctx['lux']:.0f}")
        k3.metric("People", "silent" if "presence" in silent else f"{ctx['presence']}")
        k4.metric("Session (min)", f"{ctx['session_min']:.1f}")
        k5.metric("Next block (min)", f"{ctx['next_block_min']:.0f}")
        k6.metric(f"Clock ({ctx['clock'].strftime('%a')})", ctx["clock"].strftime("%H:%M"))

        # -- mode banner
        st.markdown(
            f"### {MODE_ICONS.get(dec['mode'], dec['mode'])} "
            f"{'| 🤫 DND' if dec['dnd'] else ''} "
            f"| 💡 lamp: {dec['lamp']}"
            f" | 📅 {ctx['planned_label'] or 'no planned block'}"
        )
        reason = (f"**Reason:** activities = {', '.join(acts) or 'none'}; "
                  f"situations = {', '.join(sits) or 'none'}"
                  f"  (thresholds: noise > {app.thresholds['noise']:.0f} dB, "
                  f"session > {app.thresholds['focus_overrun']:.0f} min)")
        st.caption(reason)

        # -- alerts
        if visible:
            for a in visible:
                (st.error if a["critical"] else st.warning)(f"🔔 {a['message']}")
        else:
            st.success("No alerts right now.")
        n_pending = len(app.alert_center.pending)
        if n_pending:
            st.caption(f"{n_pending} alert(s) deferred while DND is on - "
                       "they will be released when DND lifts.")

    live()

    # --------------------------------------------------- learning (S7)
    with st.expander("🧠 Preferences - teach FocusDesk (service S7)"):
        st.caption(
            f"Learnable thresholds: noise = **{app.thresholds['noise']:.1f} dB**, "
            f"focus limit = **{app.thresholds['focus_overrun']:.1f} min** "
            "(exponential moving average, alpha = "
            f"{app.alpha})")
        b1, b2, b3, b4 = st.columns(4)
        with b1:
            if st.button("🔕 Silence noise alert\n(tolerate more noise)"):
                new = app.dismiss_noise_alert()
                st.toast(f"noise threshold -> {new}" if new else "no change")
        with b2:
            if st.button("🔔 More noise sensitivity\n(want alerts earlier)"):
                new = app.ask_noise_alerts()
                st.toast(f"noise threshold -> {new}" if new else "no change")
        with b3:
            if st.button("⏭️ Dismiss break prompt\n(longer sessions)"):
                new = app.dismiss_break_prompt()
                st.toast(f"focus limit -> {new}" if new else "no change")
        with b4:
            if st.button("☕ Start break now\n(breaks sooner)"):
                new = app.start_break()
                st.toast(f"focus limit -> {new}" if new else "no change")
