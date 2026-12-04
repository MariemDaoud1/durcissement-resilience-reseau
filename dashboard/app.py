import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

from dashboard import ui, views

st.set_page_config(page_title="Résilience Réseau", page_icon="◈", layout="wide")
ui.inject_css()

ss = st.session_state
ss.setdefault("user", {"id": "guest", "nom": "Invité"})
ss.setdefault("page", "Overview")
ss.setdefault("network", None)       # Topology
ss.setdefault("traffic", None)       # TrafficMatrix
ss.setdefault("last_analysis", None)

PAGES = {
    "Overview": views.overview,
    "Network": views.network,
    "Analysis": views.analysis,
    "Results": views.results,
    "Defense": views.defense,
    "History": views.history,
}


ui.topbar(ss)
PAGES[ss.page](ss)
