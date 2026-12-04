from __future__ import annotations

import streamlit as st

NAV = ["Overview", "Network", "Analysis", "Results", "Defense", "History"]

ACCENT = "#0E6E8C"
MUTE = "#687986"
BORDER = "#e3eaf0"

_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap');
:root {{ --mono:ui-monospace,SFMono-Regular,Menlo,monospace; --accent:{ACCENT}; --mute:{MUTE}; --border:{BORDER}; }}
html, body, [class*="css"] {{ font-family:'DM Sans','Segoe UI',system-ui,-apple-system,sans-serif; }}
#MainMenu, footer {{visibility:hidden}}
[data-testid="stSidebar"] {{display:none}}
[data-testid="stHeader"] {{background:transparent}}
.stApp {{background:linear-gradient(180deg,#f8fbfd 0%,#f5f7fb 42%,#f5f7fb 100%);color:#172b3a}}
.block-container {{padding:1.35rem 2.2rem 3rem;max-width:1440px}}
.brand {{display:flex;align-items:center;gap:11px;font:700 1.12rem 'Space Grotesk',sans-serif;letter-spacing:-.035em;color:#12384a;min-height:42px}}
.brand-mark {{width:36px;height:36px;border-radius:12px;background:#e5f3f7;display:grid;place-items:center}}
.brand-sub {{font:500 .72rem 'DM Sans',sans-serif;color:{MUTE};letter-spacing:0;margin-top:1px}}
.state {{text-align:right;min-height:42px;display:flex;align-items:center;justify-content:flex-end;gap:10px;font-size:.78rem;color:{MUTE}}}
.state-pill {{display:inline-flex;align-items:center;gap:7px;padding:7px 11px;border:1px solid {BORDER};border-radius:999px;background:#fff}}
.dot {{display:inline-block;width:8px;height:8px;border-radius:50%}}
.sep {{border-bottom:1px solid {BORDER};margin:.2rem 0 1rem}}
.page-head {{margin:.35rem 0 1.45rem}}
.page-eyebrow {{font-size:.7rem;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:{ACCENT};margin-bottom:.4rem}}
.page-title {{font:600 2rem/1.12 'Space Grotesk',sans-serif;letter-spacing:-.045em;color:#172b3a}}
.page-desc {{margin-top:.45rem;color:{MUTE};font-size:.98rem;max-width:780px;line-height:1.5}}
.section-title {{font:600 1.05rem 'Space Grotesk',sans-serif;color:#203949;margin:.25rem 0 .7rem}}
.kpi {{border:1px solid #e4eaf0;border-radius:15px;padding:17px 18px;background:rgba(255,255,255,.92);box-shadow:0 5px 18px rgba(24,52,71,.035);min-height:112px;height:100%}}
.kpi .v {{font:600 1.62rem/1.2 'Space Grotesk',sans-serif;color:#17394b;font-variant-numeric:tabular-nums}}
.kpi .l {{margin-top:7px;color:{MUTE};font-size:.7rem;font-weight:700;text-transform:uppercase;letter-spacing:.08em}}
.empty {{border:1px dashed #b9d1dc;border-radius:18px;padding:42px 26px;text-align:center;color:{MUTE};background:rgba(255,255,255,.7)}}
.stButton button {{border-radius:10px;font-weight:600;min-height:2.55rem;transition:all .15s ease}}
.stButton button[kind="primary"] {{box-shadow:0 5px 12px rgba(14,110,140,.16)}}
.stButton button:hover {{transform:translateY(-1px);border-color:#8cb8c6}}
[data-testid="stDataFrame"],[data-testid="stTable"] {{border:1px solid #e4eaf0;border-radius:12px;overflow:hidden}}
[data-testid="stMetricValue"] {{font-family:'Space Grotesk',sans-serif;font-variant-numeric:tabular-nums}}
[data-testid="stTabs"] button {{font-weight:600}}
[data-testid="stExpander"] {{border:1px solid #e4eaf0;border-radius:12px;background:rgba(255,255,255,.75)}}
.mono {{font-family:var(--mono);font-variant-numeric:tabular-nums}}
.legend {{display:flex;flex-wrap:wrap;gap:6px 14px;margin:.35rem 0 .2rem;font-size:.78rem;color:#3b5160}}
.legend span {{display:inline-flex;align-items:center;gap:6px}}
.legend i {{display:inline-block;width:18px;height:6px;border-radius:3px}}
.legend i.dash {{background:repeating-linear-gradient(90deg,#3a3f45 0 5px,transparent 5px 9px)!important}}
.steps {{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:.4rem 0 .6rem}}
.step {{border:1px solid #e4eaf0;border-radius:15px;padding:16px 18px;background:rgba(255,255,255,.92)}}
.step .n {{font:700 .7rem 'DM Sans',sans-serif;letter-spacing:.12em;color:{ACCENT};text-transform:uppercase}}
.step .t {{font:600 1.05rem 'Space Grotesk','Segoe UI',sans-serif;color:#172b3a;margin:.3rem 0 .25rem}}
.step .d {{color:{MUTE};font-size:.86rem;line-height:1.45}}
.kpi .s {{margin-top:4px;color:{MUTE};font-size:.78rem}}
.badge {{display:inline-block;padding:3px 10px;border-radius:999px;font-size:.74rem;font-weight:700;letter-spacing:.04em}}
.badge.ok {{background:#e3f5e8;color:#006c10}}
.badge.warn {{background:#fff4dc;color:#8a5a00}}
h1,h2,h3 {{font-family:'Space Grotesk',sans-serif;letter-spacing:-.035em}}
@media (max-width:800px) {{.block-container {{padding:1rem 1rem 2rem}}.page-title {{font-size:1.65rem}}.steps {{grid-template-columns:1fr}}}}
</style>
"""

_BRAND_SVG = (
    "<svg width='20' height='20' viewBox='0 0 24 24' fill='none' "
    f"stroke='{ACCENT}' stroke-width='2' stroke-linecap='round'>"
    "<circle cx='5' cy='12' r='2'/><circle cx='19' cy='6' r='2'/>"
    "<circle cx='19' cy='18' r='2'/><path d='M7 11 17 7M7 13 17 17'/></svg>"
)

_TIPS = {
    "MLU": "Utilisation maximale d’un lien (≤ 1 signifie pas de congestion).",
    "Damage": "Part du trafic non acheminé après les pannes (0 = aucun impact, 1 = tout perdu).",
    "ECMP": "Routage réparti également entre les chemins de coût égal.",
    "SRLG": "Groupe de liens qui peuvent tomber ensemble, par exemple dans une même gaine.",
    "k": "Nombre maximal d’éléments pouvant tomber simultanément.",
    "Scénario": "Ensemble précis d’éléments supposés tomber simultanément.",
    "Faisable sous attaque": "Oui signifie que tout le trafic est encore acheminé après les pannes.",
    "Certifié": "Toutes les combinaisons de k pannes ont été testées en routage optimal : "
                "aucune ne fait pire que la valeur annoncée.",
    "Saturation": "Un lien chargé au-delà de sa capacité perd l'excédent : ce trafic compte "
                  "dans le dommage, même si aucun chemin n'est coupé.",
}


def inject_css():
    st.markdown(_CSS, unsafe_allow_html=True)


def tip(term: str) -> str:
    return _TIPS.get(term, "")


def topbar(ss):
    brand, state = st.columns([2, 1])
    brand.markdown(
        f"<div class='brand'><span class='brand-mark'>{_BRAND_SVG}</span>"
        "<span>Résilience Réseau<div class='brand-sub'>Laboratoire de résilience</div></span></div>",
        unsafe_allow_html=True,
    )
    loaded = ss.get("network") is not None
    color = "#15966b" if loaded else "#a7b0b9"
    label = "Réseau prêt" if loaded else "Aucun réseau chargé"
    state.markdown(
        f"<div class='state'><span class='state-pill'><span class='dot' style='background:{color}'></span>"
        f"{label}</span><span>{ss.user['nom']}</span></div>",
        unsafe_allow_html=True,
    )
    st.markdown("<div class='sep'></div>", unsafe_allow_html=True)
    cols = st.columns(len(NAV))
    labels = {
        "Overview": "Vue d’ensemble", "Network": "Réseau", "Analysis": "Analyse",
        "Results": "Résultats", "Defense": "Renforcement", "History": "Historique",
    }
    for index, name in enumerate(NAV):
        kind = "primary" if ss.page == name else "secondary"
        if cols[index].button(labels[name], key=f"nav_{name}",
                              width="stretch", type=kind):
            ss.page = name
            st.rerun()
    st.markdown("<div class='sep'></div>", unsafe_allow_html=True)


def page_header(eyebrow: str, title: str, description: str):
    st.markdown(
        f"<div class='page-head'><div class='page-eyebrow'>{eyebrow}</div>"
        f"<div class='page-title'>{title}</div><div class='page-desc'>{description}</div></div>",
        unsafe_allow_html=True,
    )


def kpi(col, value, label, sub: str = ""):
    sub_html = f"<div class='s'>{sub}</div>" if sub else ""
    col.markdown(f"<div class='kpi'><div class='v'>{value}</div><div class='l'>{label}</div>"
                 f"{sub_html}</div>", unsafe_allow_html=True)


def graph(html: str, height: int):
    # graphe vis.js dans un iframe (st.iframe depuis Streamlit 1.56 ; repli sur l'ancienne API)
    if hasattr(st, "iframe"):
        st.iframe(html, height=height)
    else:
        import streamlit.components.v1 as components
        components.html(html, height=height)


def legend(items):
    """Légende en pastilles : items = [(libellé, couleur)] ; couleur 'dash' = pointillés."""
    html = "".join(
        f"<span><i class='dash'></i>{lab}</span>" if col == "dash"
        else f"<span><i style='background:{col}'></i>{lab}</span>" for lab, col in items)
    st.markdown(f"<div class='legend'>{html}</div>", unsafe_allow_html=True)


def steps(items):
    """Bandeau « comment ça marche » : items = [(numéro, titre, description)]."""
    html = "".join(f"<div class='step'><div class='n'>{n}</div><div class='t'>{t}</div>"
                   f"<div class='d'>{d}</div></div>" for n, t, d in items)
    st.markdown(f"<div class='steps'>{html}</div>", unsafe_allow_html=True)


def badge(text: str, ok: bool = True):
    st.markdown(f"<span class='badge {'ok' if ok else 'warn'}'>{text}</span>",
                unsafe_allow_html=True)


def empty_state(message: str):
    st.markdown(f"<div class='empty'>{message}</div>", unsafe_allow_html=True)


def glossaire():
    with st.expander("Aide — glossaire des termes"):
        for term, text in _TIPS.items():
            st.markdown(f"- **{term}** — {text}")
