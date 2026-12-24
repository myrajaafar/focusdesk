"""Context & Rules page: the two rule layers, live and inspectable."""

import streamlit as st

from core import rules
from core.state import get_app

RULE_DEFS = [
    # (layer, rule, condition text, threshold key or None)
    (1, "FocusActive", "planned block = Focus AND presence >= presence threshold", "presence"),
    (1, "MeetingActive", "planned block = Meeting AND presence >= presence threshold", "presence"),
    (1, "SlotFree", "planned block = Break / Free / none AND presence >= presence threshold", "presence"),
    (1, "DeskEmpty", "presence < presence threshold", "presence"),
    (2, "Noisy", "noise > noise threshold", "noise"),
    (2, "NoisyDuringFocus", "Noisy AND FocusActive", None),
    (2, "NoisyDuringMeeting", "Noisy AND MeetingActive", None),
    (2, "Dark", "luminosity < dark threshold AND desk occupied", "dark"),
    (2, "FocusOverrun", "FocusActive AND session > focus limit", "focus_overrun"),
    (2, "RisingNoise", "noise trend > rise threshold", "noise_rise"),
    (2, "PlannedButEmpty", "DeskEmpty AND planned block = Focus / Meeting", None),
]

THRESHOLD_META = {
    "noise": ("Noise alert threshold", "dB", 1.0),
    "focus_overrun": ("Focus time limit", "min", 1.0),
    "dark": ("Dark threshold", "lux", 10.0),
    "presence": ("Occupied threshold", "persons", 1),
    "noise_rise": ("Noise rise threshold", "dB", 1.0),
}


def _sync_widget(app, kind):
    """Keep the widget in sync when learning changes the threshold."""
    if st.session_state.get(f"fd_th_{kind}") != app.thresholds[kind]:
        st.session_state[f"fd_th_{kind}"] = app.thresholds[kind]


def page():
    app = get_app()
    st.title("Context & Rules")

    # ------------------------------------------------ live reasoning
    @st.fragment(run_every=1.0)
    def live():
        ctx, acts, sits, dec, _ = app.tick()

        r1, r2 = st.columns(2)
        with r1:
            st.subheader("Layer 1 - activities")
            if acts:
                for a in acts:
                    st.markdown(f'<div class="fd-alert fd-alert--calm">{a}</div>',
                                unsafe_allow_html=True)
            else:
                st.markdown(
                    '<div class="fd-alert fd-alert--warn">'
                    "no activity derived - presence sensor silent</div>",
                    unsafe_allow_html=True)
        with r2:
            st.subheader("Layer 2 - situations")
            if sits:
                for s in sits:
                    st.markdown(f'<div class="fd-alert fd-alert--warn">{s}</div>',
                                unsafe_allow_html=True)
            else:
                st.markdown(
                    '<div class="fd-alert fd-alert--calm">'
                    "no situation detected</div>",
                    unsafe_allow_html=True)

        st.subheader("Current context")
        cols = st.columns(4)
        cols[0].write(f"clock: **{ctx['clock'].strftime('%a %d %b %H:%M')}**")
        cols[1].write(f"planned: **{ctx['planned_label'] or 'none'}**")
        cols[2].write(f"next block in: **{ctx['next_block_min']:.0f} min**")
        cols[3].write(f"source: **{ctx['source']}**"
                      + (f" (silent: {', '.join(ctx['silent'])})" if ctx['silent'] else ""))

        st.subheader("Rules")
        rows = []
        fired = set(acts) | set(sits)
        for layer, name, cond, th_key in RULE_DEFS:
            value = app.thresholds.get(th_key) if th_key else None
            rows.append({
                "layer": layer,
                "rule": name,
                "condition": cond,
                "threshold": f"{value:g}" if value is not None else "-",
                "firing": "YES" if name in fired else "no",
            })
        st.dataframe(rows, hide_index=True, width="stretch",
                     column_config={"firing": st.column_config.TextColumn("firing")})

    live()

    # ------------------------------------------------- thresholds
    st.subheader("Thresholds (editable at runtime)")
    st.caption("Changing a value takes effect on the next tick - no restart needed.")
    cols = st.columns(3)
    for i, (kind, (label, unit, step)) in enumerate(THRESHOLD_META.items()):
        with cols[i % 3]:
            _sync_widget(app, kind)
            lo, hi = rules.BOUNDS[kind]
            st.number_input(
                f"{label} ({unit})", min_value=lo, max_value=hi,
                step=float(step) if isinstance(step, float) else step,
                key=f"fd_th_{kind}",
                on_change=lambda k=kind: app.set_threshold(k, st.session_state[f"fd_th_{k}"]),
            )
    if st.button("↺ Reset all thresholds to defaults"):
        app.reset_thresholds()
        st.rerun()
