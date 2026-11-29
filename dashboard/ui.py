from __future__ import annotations
import streamlit as st

NAV = ["Overview", "Network", "Analysis", "Results", "Defense", "History"]

ACCENT = "#0E6E8C"
MUTE = "#6b7280"
BORDER = "#e6e8ec"

_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&display=swap');
:root {{ --mono:'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace; }}
#MainMenu, header, footer {{visibility:hidden}}
[data-testid="stSidebar"] {{display:none}}
.block-container {{padding-top:1.0rem; max-width:1240px}}
.brand {{display:flex; align-items:center; gap:9px; font-family:var(--mono); font-weight:600;
        font-size:1.02rem; letter-spacing:-.02em; color:{ACCENT}; height:38px}}
.sep {{border-bottom:1px solid {BORDER}; margin:.1rem 0 1.2rem}}
.muted {{color:{MUTE}}}
.state {{text-align:right; height:38px; display:flex; align-items:center; justify-content:flex-end;
         gap:8px; font-family:var(--mono); font-size:.78rem; color:{MUTE}}}
.dot {{display:inline-block; width:8px; height:8px; border-radius:50%}}
.kpi {{border:1px solid {BORDER}; border-radius:10px; padding:14px 16px; background:#fff}}
.kpi .v {{font-family:var(--mono); font-size:1.55rem; font-weight:600; line-height:1.2;
          font-variant-numeric:tabular-nums}}
.kpi .l {{font-family:var(--mono); color:{MUTE}; font-size:.68rem; text-transform:uppercase;
          letter-spacing:.08em}}
.empty {{border:1px dashed #d3d7dd; border-radius:12px; padding:46px 24px; text-align:center;
         color:{MUTE}}}
.stButton button {{font-family:var(--mono); font-size:.82rem; letter-spacing:.02em}}
[data-testid="stMetricValue"], [data-testid="stDataFrame"], [data-testid="stTable"],
[data-testid="stDataFrameResizable"] {{font-family:var(--mono); font-variant-numeric:tabular-nums}}
.mono {{font-family:var(--mono); font-variant-numeric:tabular-nums}}
h2, h3 {{letter-spacing:-.01em}}
</style>
"""

_BRAND_SVG = (
    "<svg width='20' height='20' viewBox='0 0 24 24' fill='none' "
    f"stroke='{ACCENT}' stroke-width='2' stroke-linecap='round'>"
    "<circle cx='5' cy='12' r='2'/><circle cx='19' cy='6' r='2'/>"
    "<circle cx='19' cy='18' r='2'/><path d='M7 11 17 7M7 13 17 17'/></svg>"
)

_TIPS = {
    "MLU": "Maximum Link Utilization : charge du lien le plus sollicité (≤ 1 = pas de congestion).",
    "Damage": "Proportion du trafic non acheminé après défaillance (0 = aucun impact, 1 = tout perdu).",
    "ECMP": "Equal-Cost Multi-Path : routage réparti sur les plus courts chemins de coût égal.",
    "SRLG": "Shared Risk Link Group : liens qui tombent ensemble (ex. même gaine).",
    "k": "Nombre maximal d'éléments pouvant défaillir en même temps (critère N-k).",
    "Scénario": "Scénario de défaillance : un ensemble précis d'éléments supposés tomber ensemble.",
    "Faisable sous attaque": "Oui = le réseau achemine encore 100% du trafic malgré les pannes ; "
                             "non = le pire scénario fait perdre du trafic (réseau vulnérable).",
}


def inject_css():
    st.markdown(_CSS, unsafe_allow_html=True)


def tip(term: str) -> str:
    return _TIPS.get(term, "")


def topbar(ss):
    cols = st.columns([1.6] + [1.0] * len(NAV) + [1.3])
    cols[0].markdown(f"<div class='brand'>{_BRAND_SVG}Résilience&nbsp;Réseau</div>",
                     unsafe_allow_html=True)
    for i, name in enumerate(NAV):
        kind = "primary" if ss.page == name else "secondary"
        if cols[i + 1].button(name, key=f"nav_{name}", use_container_width=True, type=kind):
            ss.page = name
            st.rerun()
    loaded = ss.get("network") is not None
    color = "#1D9E75" if loaded else "#c0c4cc"
    label = "réseau chargé" if loaded else "aucun réseau"
    cols[-1].markdown(
        f"<div class='state'><span class='dot' style='background:{color}'></span>"
        f"{label}<span style='color:#c7cbd1'>|</span>{ss.user['nom']}</div>",
        unsafe_allow_html=True,
    )
    st.markdown("<div class='sep'></div>", unsafe_allow_html=True)


def kpi(col, value, label):
    col.markdown(f"<div class='kpi'><div class='v'>{value}</div><div class='l'>{label}</div></div>",
                 unsafe_allow_html=True)


def empty_state(message: str):
    st.markdown(f"<div class='empty'>{message}</div>", unsafe_allow_html=True)


def glossaire():
    with st.expander("Aide — glossaire des termes"):
        for term, txt in _TIPS.items():
            st.markdown(f"- **{term}** — {txt}")
