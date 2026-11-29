import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

from dashboard.auth import creer_compte, verifier
from dashboard import ui, views

st.set_page_config(page_title="Résilience Réseau", page_icon="◈", layout="wide")
ui.inject_css()

ss = st.session_state
ss.setdefault("user", None)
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


def page_connexion():
    _, mid, _ = st.columns([1, 1.1, 1])
    with mid:
        st.markdown("<div style='height:8vh'></div>", unsafe_allow_html=True)
        st.markdown("### Résilience Réseau")
        st.caption("Analyse et durcissement de la résilience des réseaux.")
        t_login, t_signup = st.tabs(["Connexion", "Créer un compte"])
        with t_login:
            with st.form("login"):
                email = st.text_input("Email")
                p = st.text_input("Password", type="password")
                if st.form_submit_button("Se connecter", use_container_width=True):
                    ok, nom = verifier(email, p)
                    if ok:
                        ss.user = {"id": email.strip().lower(), "nom": nom}
                        st.rerun()
                    else:
                        st.error("Email ou mot de passe incorrect.")
        with t_signup:
            with st.form("signup"):
                nom = st.text_input("Nom")
                email = st.text_input("Email", key="su_email")
                p = st.text_input("Password", type="password", key="su_p")
                if st.form_submit_button("Créer le compte", use_container_width=True):
                    ok, msg = creer_compte(nom, email, p)
                    (st.success if ok else st.error)(msg)


if ss.user is None:
    page_connexion()
else:
    ui.topbar(ss)
    PAGES[ss.page](ss)
