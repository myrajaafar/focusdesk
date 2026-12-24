"""FocusDesk dashboard: state band, instruments, alerts and controls."""

import streamlit as st

from core.context_manager import SCENARIOS
from core.state import get_app

# Demo scenarios with display names (values stay the machine keys).
SCENARIO_LABELS = {
    "normal": "Ordinary day",
    "noisy": "Noisy room",
    "dark": "Dim room",
    "empty": "Empty desk",
    "focus_overrun": "Long focus session",
    "meeting": "Meeting time",
}

MODE_WORD = {
    "DeepWork": "Deep work",
    "Meeting": "Meeting",
    "Break": "Break",
    "Idle": "Idle",
    "Off": "Off",
}

MODE_CLASS = {
    "DeepWork": "deepwork",
    "Meeting": "meeting",
    "Break": "break",
    "Idle": "idle",
    "Off": "off",
}

SENSORS = {
    "noise": {"label": "Noise", "unit": "dB", "range": (30.0, 100.0), "step": 0.5, "default": 45.0},
    "lux": {"label": "Luminosity", "unit": "lux", "range": (0.0, 800.0), "step": 5.0, "default": 400.0},
    "presence": {"label": "People", "unit": "persons", "range": (0, 10), "step": 1, "default": 4},
}


def _callbacks(app):
    def on_scenario():
        label = st.session_state["fd_scenario"]
        key = next((k for k, v in SCENARIO_LABELS.items() if v == label), "normal")
        try:
            app.ctx_mgr.sim.set_scenario(key)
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

    # ------------------------------------------------ live state section
    @st.fragment(run_every=1.0)
    def live():
        # apply manual sensor overrides
        for name in SENSORS:
            if st.session_state.get(f"fd_ovr_{name}"):
                app.ctx_mgr.sim.manual[name] = st.session_state[f"fd_val_{name}"]
            else:
                app.ctx_mgr.sim.manual.pop(name, None)

        ctx, acts, sits, dec, visible = app.tick()

        # -- the state band: what the desk is doing right now
        pills = []
        pills.append(f"DND {'on' if dec['dnd'] else 'off'}")
        pills.append(f"lamp {dec['lamp'].lower()}")
        pills.append(ctx["planned_label"] or "no planned block")
        pills_html = "".join(f'<span class="fd-pill">{p}</span>' for p in pills)
        reason = (f"activities = {', '.join(acts) or 'none'}; "
                  f"situations = {', '.join(sits) or 'none'}")
        st.markdown(
            f'<div class="fd-band fd-band--{MODE_CLASS[dec["mode"]]}">'
            f'<div class="fd-band__state">{MODE_WORD[dec["mode"]]}</div>'
            f'<div class="fd-band__pills">{pills_html}</div>'
            f'<div class="fd-band__reason">{reason}</div>'
            f"</div>",
            unsafe_allow_html=True,
        )

        # -- instrument row
        silent = set(ctx["silent"])
        k1, k2, k3, k4, k5, k6 = st.columns(6)
        noise_silent = "noise" in silent
        trend = ctx["trend_noise"]
        k1.metric("Noise, dB",
                  "silent" if noise_silent else f"{ctx['noise']}",
                  delta=None if (noise_silent or trend is None) else f"{trend}",
                  delta_color="inverse",
                  help="sensor silent: dependent rules are not firing" if noise_silent else None)
        k2.metric("Light, lux", "silent" if "lux" in silent else f"{ctx['lux']:.0f}")
        k3.metric("People", "silent" if "presence" in silent else f"{ctx['presence']}")
        k4.metric("Session, min", f"{ctx['session_min']:.1f}")
        k5.metric("Next block, min", f"{ctx['next_block_min']:.0f}")
        k6.metric(f"Clock, {ctx['clock'].strftime('%a')}", ctx["clock"].strftime("%H:%M"))

        # -- alerts
        if visible:
            for a in visible:
                cls = "fd-alert--crit" if a["critical"] else "fd-alert--warn"
                st.markdown(
                    f'<div class="fd-alert {cls}">{a["message"]}</div>',
                    unsafe_allow_html=True)
        else:
            st.markdown(
                '<div class="fd-alert fd-alert--calm">'
                "All quiet - nothing needs attention.</div>",
                unsafe_allow_html=True)
        n_pending = len(app.alert_center.pending)
        if n_pending:
            st.caption(f"{n_pending} alert(s) held back while DND is on - "
                       "they appear as soon as DND lifts.")

    live()

    # -------------------------------------------------------- controls
    st.markdown("**Scenario and source**")
    c1, c2, c3, c4 = st.columns([2.2, 1, 1.4, 2])
    with c1:
        st.selectbox("Scenario", list(SCENARIO_LABELS.values()),
                     key="fd_scenario", on_change=cb["scenario"])
    with c2:
        st.selectbox("Clock speed", ["x1", "x60", "x600"], key="fd_speed",
                     on_change=cb["speed"])
    with c3:
        st.selectbox("Context source", ["internal", "mqtt"], key="fd_source",
                     on_change=cb["source"],
                     help="mqtt reads from Mosquitto - start it with: python sensor_publisher.py")
    with c4:
        if app.mqtt.connected:
            status, cls = "Broker connected", "fd-alert--calm"
        elif st.session_state.get("fd_source") == "mqtt":
            status, cls = "Broker offline - readings unavailable", "fd-alert--crit"
        else:
            status, cls = "Internal simulator", "fd-alert--calm"
        st.markdown(f'<div class="fd-alert {cls}" style="margin-top:28px">{status}</div>',
                    unsafe_allow_html=True)

    with st.expander("What-if: override a sensor"):
        cols = st.columns(len(SENSORS))
        for col, (name, spec) in zip(cols, SENSORS.items()):
            with col:
                use = st.checkbox(f"use {spec['label'].lower()}", key=f"fd_ovr_{name}")
                st.slider(spec["label"] + f" ({spec['unit']})",
                          spec["range"][0], spec["range"][1],
                          spec["default"], step=spec["step"],
                          key=f"fd_val_{name}", disabled=not use)

    # --------------------------------------------------- decision overrides
    st.markdown("**Your overrides**")
    st.caption("The rules decide; you always get the last word.")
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

    # --------------------------------------------------- learning (S7)
    with st.expander("Teach FocusDesk - your corrections move two thresholds"):
        st.caption(
            f"noise alert at {app.thresholds['noise']:.1f} dB, "
            f"focus limit at {app.thresholds['focus_overrun']:.1f} min "
            f"(learning rate {app.alpha})")
        b1, b2, b3, b4 = st.columns(4)
        with b1:
            if st.button("Silence noise alerts"):
                new = app.dismiss_noise_alert()
                st.toast(f"noise threshold -> {new}" if new else "no change")
        with b2:
            if st.button("More noise sensitivity"):
                new = app.ask_noise_alerts()
                st.toast(f"noise threshold -> {new}" if new else "no change")
        with b3:
            if st.button("Dismiss the break prompt"):
                new = app.dismiss_break_prompt()
                st.toast(f"focus limit -> {new}" if new else "no change")
        with b4:
            if st.button("Start break now"):
                new = app.start_break()
                st.toast(f"focus limit -> {new}" if new else "no change")
