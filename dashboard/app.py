import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

from dashboard import ui, views

LOGO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "branding", "Logo")
st.set_page_config(page_title="TREMPE — Résilience réseau",
                   page_icon=os.path.join(LOGO, "export", "symbol", "favicon-32.png"), layout="wide")
st.logo(os.path.join(LOGO, "trempe-horizontal.svg"), size="large",
        icon_image=os.path.join(LOGO, "trempe-symbol.svg"))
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
