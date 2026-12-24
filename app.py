"""FocusDesk - a context-aware study/work desk environment.

Run with:  streamlit run app.py
"""

import streamlit as st

from ui import context_rules, dashboard, evaluation, history, settings, theme

st.set_page_config(
    page_title="FocusDesk",
    page_icon="🖥️",
    layout="wide",
    initial_sidebar_state="expanded",
)

theme.inject()

with st.sidebar:
    st.markdown(
        '<div class="fd-brand">FocusDesk</div>'
        '<div class="fd-brand-sub">a desk that reads the room</div>',
        unsafe_allow_html=True,
    )

nav = st.navigation(
    {
        "FocusDesk": [
            st.Page(dashboard.page, title="Dashboard", icon=":material/dashboard:",
                    default=True, url_path="dashboard"),
            st.Page(context_rules.page, title="Context & Rules", icon=":material/schema:",
                    url_path="rules"),
            st.Page(evaluation.page, title="Evaluation", icon=":material/assessment:",
                    url_path="evaluation"),
            st.Page(history.page, title="History", icon=":material/history:",
                    url_path="history"),
            st.Page(settings.page, title="Settings", icon=":material/settings:",
                    url_path="settings"),
        ]
    },
    position="sidebar",
)
nav.run()
