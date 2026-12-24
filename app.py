"""FocusDesk - a context-aware study/work desk environment.

Run with:  streamlit run app.py
"""

import streamlit as st

from ui import context_rules, dashboard, evaluation, history, settings

st.set_page_config(
    page_title="FocusDesk",
    page_icon="🖥️",
    layout="wide",
    initial_sidebar_state="expanded",
)

nav = st.navigation(
    {
        "FocusDesk": [
            st.Page(dashboard.page, title="Dashboard", icon="🏠",
                    default=True, url_path="dashboard"),
            st.Page(context_rules.page, title="Context & Rules", icon="🧠",
                    url_path="rules"),
            st.Page(evaluation.page, title="Evaluation", icon="📊",
                    url_path="evaluation"),
            st.Page(history.page, title="History", icon="📈",
                    url_path="history"),
            st.Page(settings.page, title="Settings", icon="⚙️",
                    url_path="settings"),
        ]
    },
    position="sidebar",
)
nav.run()
