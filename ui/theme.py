"""FocusDesk visual theme: one state band, instrument rows, quiet surfaces.

Injected once from app.py. All colours and type come from the design
tokens below; nothing else in the UI hardcodes a colour.
"""

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,500;0,9..144,600;1,9..144,500&display=swap');

:root {
  --paper: #F4F6F3;
  --surface: #FFFFFF;
  --ink: #1C2320;
  --ink-soft: #5C665F;
  --pine: #1E4D3B;
  --amber: #C2761B;
  --crit: #B3402F;
  --line: #DCE2DB;
}

.stApp, .main { background: var(--paper); }

/* ---------------------------------------------------- typography */
.stApp h1, .stApp h2, .stApp h3 {
  font-family: 'Fraunces', Georgia, serif !important;
  color: var(--ink) !important;
  font-weight: 600 !important;
  letter-spacing: -0.01em;
}
.stApp h1 { font-size: 1.9rem !important; }
.stApp h2 { font-size: 1.3rem !important; margin-top: 30px; }
.stApp h3 { font-size: 1.05rem !important; }
p, li, label { color: var(--ink); }

/* ------------------------------------------------------------ sidebar */
[data-testid="stSidebar"] {
  background: var(--surface);
  border-right: 1px solid var(--line);
}
.fd-brand {
  font-family: 'Fraunces', Georgia, serif;
  font-size: 1.35rem;
  font-weight: 600;
  color: var(--pine);
  line-height: 1.1;
  border-top: 1px solid var(--line);
  padding-top: 16px;
  margin-top: 10px;
}
.fd-brand-sub {
  font-size: 0.78rem;
  color: var(--ink-soft);
  margin-top: 2px;
}
[data-testid="stSidebarNav"] a {
  border-radius: 6px;
  font-size: 0.9rem;
}

/* ------------------------------------------------------- state band */
.fd-band {
  border-radius: 10px;
  padding: 24px 30px 22px;
  color: #FFFFFF;
  background: var(--pine);
  transition: background-color 0.6s ease;
  margin: 4px 0 2px;
}
.fd-band--deepwork { background: #1E4D3B; }
.fd-band--meeting  { background: #34506B; }
.fd-band--break    { background: #8A6234; }
.fd-band--idle     { background: #5F6B64; }
.fd-band--off      { background: #2E3330; }
.fd-band__state {
  font-family: 'Fraunces', Georgia, serif;
  font-size: 42px;
  font-weight: 600;
  line-height: 1.04;
  letter-spacing: -0.015em;
}
.fd-band__pills {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 14px;
}
.fd-pill {
  border: 1px solid rgba(255, 255, 255, 0.42);
  border-radius: 999px;
  padding: 2px 12px;
  font-size: 12.5px;
  color: rgba(255, 255, 255, 0.92);
}
.fd-band__reason {
  margin-top: 13px;
  font-size: 13px;
  color: rgba(255, 255, 255, 0.78);
}

/* -------------------------------------------------- instrument row */
[data-testid="stColumn"] + [data-testid="stColumn"] [data-testid="stMetric"] {
  border-left: 1px solid var(--line);
}
[data-testid="stMetric"] {
  background: transparent;
  border: none;
  padding: 2px 12px;
}
[data-testid="stMetricLabel"] {
  color: var(--ink-soft);
  font-size: 0.73rem;
}
[data-testid="stMetricValue"] {
  font-family: 'Fraunces', Georgia, serif;
  font-weight: 600;
  font-size: 1.42rem;
  color: var(--ink);
}
[data-testid="stMetricDelta"] {
  font-size: 0.78rem;
  background: transparent;
}

/* ------------------------------------------------------ alert strips */
.fd-alert {
  border-radius: 6px;
  padding: 10px 16px;
  font-size: 0.92rem;
  margin: 6px 0;
  color: var(--ink);
}
.fd-alert--crit {
  background: #FBEFEC;
  border-left: 4px solid var(--crit);
}
.fd-alert--warn {
  background: #FAF3E7;
  border-left: 4px solid var(--amber);
}
.fd-alert--calm {
  background: #EAF2EC;
  border-left: 4px solid var(--pine);
}

/* ----------------------------------------------------------- widgets */
[data-testid="stButton"] button {
  border-radius: 6px;
  border: 1px solid var(--line);
  background: var(--surface);
  color: var(--ink);
  font-size: 0.85rem;
}
[data-testid="stButton"] button:hover {
  border-color: var(--pine);
  color: var(--pine);
}
[data-testid="stExpander"] {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 8px;
}
[data-testid="stSelectbox"], [data-testid="stTextInput"] input,
[data-testid="stNumberInput"] input {
  border-radius: 6px;
}
[data-testid="stRadio"] label { font-size: 0.88rem; }

/* --------------------------------------------------- quiet surfaces */
.fd-panel {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 14px 18px;
  margin: 8px 0;
}
.fd-note { font-size: 0.83rem; color: var(--ink-soft); }
</style>
"""


def inject():
    import streamlit as st
    st.markdown(CSS, unsafe_allow_html=True)
