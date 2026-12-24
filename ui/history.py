"""History page: context charts, alert log, overrides, learned thresholds."""

from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

from data import database as db


def _df(rows, cols):
    if not rows:
        return pd.DataFrame(columns=cols)
    return pd.DataFrame(rows)[cols]


@st.fragment(run_every=15.0)
def _live_history():
    st.subheader("Context over the last 30 minutes")
    hist = db.recent_history(minutes=30)
    if not hist:
        st.info("No history yet - let the dashboard run for a moment.")
        return
    df = _df(hist, ["ts", "noise", "lux", "presence", "session_min", "mode"])
    df["ts"] = pd.to_datetime(df["ts"])
    df = df.set_index("ts")

    c1, c2 = st.columns(2)
    with c1:
        st.caption("Noise (dB)")
        st.line_chart(df["noise"], height=200)
    with c2:
        st.caption("Luminosity (lux)")
        st.line_chart(df["lux"], height=200)
    c3, c4 = st.columns(2)
    with c3:
        st.caption("Focus session (min)")
        st.line_chart(df["session_min"], height=200)
    with c4:
        st.caption("Presence (persons)")
        st.line_chart(df["presence"], height=200)


def page():
    st.title("📈 History")

    _live_history()

    st.subheader("Alerts")
    alerts = db.recent_alerts(30)
    if alerts:
        st.dataframe(
            pd.DataFrame(alerts)[["ts", "message", "critical"]],
            hide_index=True, use_container_width=True)
    else:
        st.caption("No alerts recorded yet.")

    st.subheader("User overrides")
    ovr = db.recent_overrides(30)
    if ovr:
        st.dataframe(
            pd.DataFrame(ovr)[["ts", "kind", "value"]],
            hide_index=True, use_container_width=True)
    else:
        st.caption("No overrides yet.")

    st.subheader("Learned thresholds")
    c1, c2 = st.columns(2)
    for col, kind, label in ((c1, "noise", "Noise threshold (dB)"),
                             (c2, "focus_overrun", "Focus limit (min)")):
        with col:
            rows = db.threshold_history(kind)
            if rows:
                series = pd.Series(
                    [v for _, v in rows],
                    index=pd.to_datetime([t for t, _ in rows]),
                    name=label)
                st.line_chart(series, height=200)
            else:
                st.caption(f"{label}: no learning events yet.")
