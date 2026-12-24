"""Settings page: sensor faults, MQTT parameters, learning rate, model."""

from datetime import datetime

import streamlit as st

from core import ml_engine
from core.state import get_app


def page():
    app = get_app()
    st.title("⚙️ Settings")

    # --------------------------------------------------- sensor faults
    st.subheader("Sensor faults")
    st.caption("A faulted sensor disappears from the context; rules that "
               "depend on it simply stop firing.")
    sim = app.ctx_mgr.sim
    cols = st.columns(3)
    for col, name in zip(cols, ("noise", "lux", "presence")):
        with col:
            fault = st.checkbox(f"Simulate {name} fault", key=f"fd_fault_{name}")
            if fault:
                sim.faults.add(name)
            else:
                sim.faults.discard(name)

    # ------------------------------------------------------- MQTT
    st.subheader("MQTT")
    c1, c2, c3 = st.columns(3)
    c1.metric("Broker", f"{app.mqtt.broker}:{app.mqtt.port}")
    c2.metric("Status", "connected" if app.mqtt.connected else "disconnected")
    c3.metric("Silence timeout", f"{app.ctx_mgr.silence_s:.0f} s")
    app.ctx_mgr.silence_s = st.number_input(
        "Silence timeout (seconds)", 5, 120, int(app.ctx_mgr.silence_s),
        help="no reading for this long = sensor silent, value dropped from context")
    st.caption("Publish readings with: `python sensor_publisher.py <scenario>`")

    # --------------------------------------------- learning parameters
    st.subheader("Preference learning")
    app.alpha = st.slider("EMA learning rate (alpha)", 0.05, 0.90, app.alpha, 0.05,
                          help="how fast learned thresholds move toward user behavior")

    # --------------------------------------------------- model
    st.subheader("Random Forest")
    if app.model:
        m = app.model["metrics"]
        st.caption(f"loaded model: {m['n_samples']} samples, accuracy "
                   f"{m['accuracy'] * 100:.2f} %, agreement "
                   f"{m['agreement_fresh'] * 100:.2f} % (seed {m['seed']})")
    if st.button("Retrain model (python train_model.py equivalent)"):
        with st.spinner("training..."):
            app.model = ml_engine.train_and_save()
        st.success("model retrained and saved to models/focusdesk_rf.joblib")
        st.rerun()

    # --------------------------------------------------- maintenance
    st.subheader("Maintenance")
    m1, m2 = st.columns(2)
    with m1:
        if st.button("↺ Reset all thresholds"):
            app.reset_thresholds()
            st.success("thresholds restored to defaults")
    with m2:
        if st.button("⏮ Reset simulated clock to Monday 09:00"):
            sim.clock = datetime(2027, 1, 4, 9, 0)
            sim.session_min = 0.0
            sim._last_planned = None
            st.success("clock reset")

    st.subheader("About")
    st.markdown(
        "FocusDesk is a context-aware study/work desk environment: it senses "
        "noise, luminosity, presence and your schedule, reasons about the "
        "situation with a two-layer rule engine inside a MAPE-K loop, and "
        "adapts focus mode, DND, lighting and alerts - non-intrusively."
    )
