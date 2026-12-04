from __future__ import annotations
import pandas as pd
import streamlit as st
import altair as alt

from dashboard import ui, engine, netio, charts
from dashboard import history as hist


def _goto(ss, page: str, label: str, primary=True):
    if st.button(label, type="primary" if primary else "secondary"):
        ss.page = page
        st.rerun()


# ================================================================== Overview
def overview(ss):
    ui.page_header("LABORATOIRE", "Vue d’ensemble", "Suivez votre réseau, lancez une analyse de pannes et identifiez les renforcements utiles.")
    topo = ss.get("network")
    if topo is None:
        ui.empty_state(
            "Aucun réseau chargé.<br>"
            "Commencez par <b>construire</b> une topologie ou <b>importer</b> un fichier CSV."
        )
        st.write("")
        _goto(ss, "Network", "Créer ou importer un réseau →")
        _why_guided()
        return

    traffic = ss.get("traffic")
    la = ss.get("last_analysis")
    m = st.columns(5)
    ui.kpi(m[0], len(topo.nodes), "nœuds")
    ui.kpi(m[1], len(topo.edges), "liens")
    ui.kpi(m[2], len(traffic.demands) if traffic else 0, "demandes")
    ui.kpi(m[3], f"{sum(topo.capacity.values()):g}", "capacité totale")
    ui.kpi(m[4], "—" if not la else ("Résilient" if la["resilient"] else "Vulnérable"),
           "dernière analyse")

    st.write("")
    c1, c2 = st.columns([2.4, 1])
    with c1:
        st.markdown("**Topologie actuelle**")
        ui.graph(engine.graphe_html(topo, height=360), 375)
    with c2:
        st.markdown("**Actions**")
        _goto(ss, "Analysis", "Configurer une analyse →")
        _goto(ss, "Network", "Changer de réseau", primary=False)

    st.write("")
    ui.glossaire()
    _why_guided()



NOMS = {"Greedy": "Glouton", "Random": "Aléatoire", "Hybrid": "Hybride", "GNN": "GNN v3"}


def _nom(m: str) -> str:
    return NOMS.get(m, m)


def _why_guided():
    st.divider()
    st.markdown("<div class='section-title'>Comment ça marche</div>", unsafe_allow_html=True)
    ui.steps([
        ("1 · Évaluer", "Routage et saturation",
         "Le trafic est routé (ECMP) ; le dommage compte le trafic coupé <b>et</b> le trafic "
         "perdu sur les liens saturés. Un flot exact (LP) sert de juge."),
        ("2 · Attaquer", "GNN + recherche",
         "Un GNN entraîné sur des optimums certifiés classe les liens ; une recherche en "
         "faisceau et des échanges locaux trouvent les pires combinaisons de k pannes."),
        ("3 · Renforcer", "MILP robuste",
         "Attaquant et défenseur jouent à tour de rôle : le MILP choisit tous les renforts "
         "ensemble ; le résultat est certifié par une attaque exhaustive."),
    ])
    _performance()


def _pct(x):
    return "—" if x is None else f"{x:.0%}"


def _performance():
    b = engine.benchmarks()
    st.markdown("<div class='section-title'>Performances mesurées</div>", unsafe_allow_html=True)
    if not b:
        st.caption("Aucun benchmark trouvé. Lancez `python -m scripts.benchmark_attack` et "
                   "`python -m scripts.benchmark_defense` : les chiffres s'afficheront ici.")
        return
    a = b.get("attaque")
    if a:
        m = st.columns(4)
        ui.kpi(m[0], _pct(a["gnn_pct_optimum"]), "du pire cas optimal",
               f"GNN v3 · glouton {_pct(a['glouton_pct_optimum'])}")
        ui.kpi(m[1], _pct(a["gnn_optimal"]), "optimum exact atteint",
               f"des cas · glouton {_pct(a['glouton_optimal'])}")
        ui.kpi(m[2], _pct(a["gnn_vs_glouton_grand"]), "dommage vs glouton",
               f"réseaux de {', '.join(map(str, a['tailles']))} nœuds")
        if a["evals_gnn_grand"] and a["evals_glouton_grand"]:
            ui.kpi(m[3], f"{a['evals_glouton_grand'] / a['evals_gnn_grand']:.1f}×",
                   "moins d'évaluations", "que le glouton (grands réseaux)")
        st.caption(f"Réseaux jamais vus à l'entraînement : {a['n_petits']} petits (optimum par "
                   f"énumération exhaustive) et {a['n_grands']} grands.")
    d = b.get("defense")
    if d:
        pires = d["pire_moyen"]
        cols = st.columns(len(pires))
        for c, (m, v) in zip(cols, pires.items()):
            ui.kpi(c, f"{v:.0%}", m, "pire dommage certifié")
        st.caption(f"Défense, même budget pour tous, {d['n']} réseaux : pire dommage N-k "
                   "restant après renforcement (plus bas = mieux).")


# ================================================================== Analysis
def analysis(ss):
    ui.page_header("ÉVALUATION", "Analyser les pannes",
                   "Comparez les stratégies d’attaque et mesurez leur impact sur le trafic.")
    topo = ss.get("network")
    if topo is None:
        ui.empty_state("Chargez d'abord un réseau dans <b>Réseau</b>.")
        st.write("")
        _goto(ss, "Network", "→ Réseau")
        return
    traffic = ss.get("traffic")

    st.caption("Configurez le modèle de défaillance et la stratégie, puis lancez l'analyse.")
    c1, c2 = st.columns(2)
    with c1:
        type_opts = ["link", "node"] + (["srlg"] if topo.srlg else [])
        kinds = st.multiselect("Types attaquables", type_opts, default=["link"],
                               format_func={"link": "liens", "node": "nœuds",
                                            "srlg": "SRLG"}.get, help=ui.tip("SRLG"))
        pool = engine.pool_size(topo, kinds)
        if not kinds or pool == 0:
            st.error("Sélectionnez au moins un type d'élément attaquable.")
            return
        k = st.slider("k — pannes simultanées", 1, pool, min(2, pool), help=ui.tip("k"))
        st.caption(f"Jusqu'à {pool} élément(s) attaquable(s) pour ce réseau.")
        budget = st.number_input("Budget d'évaluation", 100, 1_000_000, 5000, step=100,
                                 help="Nombre maximal d'appels à l'évaluateur (borne le coût "
                                      "quand les combinaisons sont trop nombreuses).")
    with c2:
        method = st.selectbox("Méthode d'attaque", engine.METHODES, format_func=_nom,
                              index=engine.METHODES.index("Hybrid"),
                              help="Hybride : lance toutes les méthodes et garde la pire "
                                   "attaque. Aléatoire / Glouton / GNN v3 : une seule stratégie.")
        evaluator = st.selectbox("Évaluateur", engine.EVALUATEURS,
                                 help="Fast ECMP : plus courts chemins + saturation (rapide, "
                                      "majorant). Exact Flow : routage optimal (LP, plus lent).")
        if method == "Hybrid":
            st.caption("Lance Aléatoire + Glouton" + (" + GNN v3" if engine.gnn_disponible() else
                                                     " (modèle GNN non entraîné)")
                       + " et garde l'attaque la plus dommageable.")
        elif method == "GNN" and not engine.gnn_disponible():
            st.warning("Modèle GNN non entraîné (`python -m scripts.train_gnn`).")
        if evaluator == "Exact Flow" and method in ("Greedy", "Hybrid") and len(topo.edges) > 40:
            st.warning("Exact Flow + glouton sur un grand réseau : l'analyse peut être longue.")

    from math import comb
    if pool > 14 and comb(pool, min(k, pool)) > budget:
        st.caption("Beaucoup de combinaisons : le classement des scénarios sera "
                   "échantillonné (borné par le budget), les attaques restent exactes.")

    disabled = method == "GNN" and not engine.gnn_disponible()
    if st.button("Lancer l'analyse", type="primary", disabled=disabled):
        try:
            with st.status("Analyse en cours…", expanded=True) as status:
                res = engine.run_analysis(topo, traffic, k, kinds, budget, method, evaluator,
                                          progress=st.write)
                status.update(label=f"Analyse terminée en {res['exec_time']:.1f} s",
                              state="complete", expanded=False)
        except Exception as e:
            st.error(f"Erreur du backend : {e}")
            return
        ss.last_analysis = res
        ss.pop("replay", None)
        hist.enregistrer(ss.user["id"], topo, res)
        st.rerun()

    res = ss.get("last_analysis")
    if res:
        st.divider()
        st.markdown("<div class='section-title'>Dernier résultat</div>", unsafe_allow_html=True)
        _kpis(res)
        gagnante = f" (meilleure : {_nom(res['source'].capitalize()) if res['source'] != 'gnn' else 'GNN v3'})" \
            if res["method"] == "Hybrid" else ""
        st.caption(f"Méthode {_nom(res['method'])}{gagnante} · évaluateur {res['evaluator']} · "
                   f"scénario : {', '.join(res['elements']) or '—'}")
        _goto(ss, "Results", "Voir les résultats détaillés →")


def _kpis(res):
    m = st.columns(5)
    ui.kpi(m[0], f"{res['damage']:.0%}", "trafic perdu")
    ui.kpi(m[1], f"{res['mlu']:.2f}", "MLU")
    ui.kpi(m[2], len(res["elements"]), "éléments en panne")
    ui.kpi(m[3], "oui" if res["feasible"] else "non", "faisable sous attaque")
    t = res["exec_time"]
    ui.kpi(m[4], f"{t * 1000:.0f} ms" if t < 1 else f"{t:.1f} s", "temps")


# ================================================================== Results
def results(ss):
    ui.page_header("RAPPORT", "Résultats de l’analyse",
                   "Explorez les dommages, la charge des liens et les scénarios trouvés.")
    res = ss.get("last_analysis")
    topo = ss.get("network")
    traffic = ss.get("traffic")
    if res is None or topo is None:
        ui.empty_state("Aucun résultat. Lancez une analyse dans <b>Analyse</b>.")
        st.write("")
        _goto(ss, "Analysis", "→ Analyse")
        return

    _kpis(res)
    st.caption(f"Trafic perdu — {ui.tip('Damage')}   ·   MLU — {ui.tip('MLU')}   ·   "
               f"{ui.tip('Saturation')}")

    tab_sc, tab_cmp, tab_prof, tab_crit = st.tabs(
        ["Scénarios", "Comparaison des méthodes", "Profil N-k", "Éléments critiques"])

    # --- scénarios : carte de charge + relecture ---
    with tab_sc:
        if not res["scenarios"]:
            st.write("Aucun scénario (k > nombre d'éléments).")
        else:
            labels = [f"#{i + 1} · {', '.join(s['elements'])} · perte {s['dommage']:.0%} · "
                      f"MLU {s['mlu']:.2f}" for i, s in enumerate(res["scenarios"])]
            idx = st.selectbox("Scénario", range(len(labels)), format_func=lambda i: labels[i])
            sc = res["scenarios"][idx]
            steps = engine.replay(topo, traffic, sc["elements"]) if traffic else []
            n = len(steps)
            step = st.slider("Relecture : nombre de pannes appliquées", 0, n, n,
                             help="Rejoue l'attaque panne par panne pour voir le trafic se "
                                  "reporter et les liens saturer.") if n > 1 else n
            applied = [s["élément"] for s in steps[:step]]
            g1, g2 = st.columns([2, 1])
            with g1:
                util = engine.link_utilisation(topo, traffic, applied)
                ui.graph(engine.graphe_html(topo, highlight=applied, height=400,
                                                   utilisation=util), 415)
                ui.legend(engine.LEGENDE_CHARGE[:-1] + [("en panne", "dash")])
            with g2:
                det = engine.scenario_details(topo, traffic, applied)
                total = traffic.total if traffic else 0.0
                cur = steps[step - 1] if step else {"dommage": 0.0, "mlu": max(
                    (u for _l, u in util.values()), default=0.0)}
                sat = sum(1 for _l, u in util.values() if u > 1)
                st.markdown("<div class='section-title'>Après "
                            f"{step} panne{'s' if step > 1 else ''}</div>", unsafe_allow_html=True)
                st.markdown(
                    f"- trafic perdu : **{cur['dommage']:.0%}** "
                    f"({cur['dommage'] * total:.1f} / {total:.1f})\n"
                    f"- MLU : **{cur['mlu']:.2f}**\n"
                    f"- liens saturés : **{sat}**\n"
                    f"- paires déconnectées : **{len(det['disconnected_pairs'])}**\n"
                    f"- liens opérationnels : {det['operational_links']}/{len(topo.edges)}")
                if det["disconnected_pairs"]:
                    st.caption("Déconnectées : " + ", ".join(
                        f"{s}→{t}" for s, t in det["disconnected_pairs"][:8]))
            if n > 1:
                df = pd.DataFrame([{"étape": f"{s['étape']} · {s['élément']}",
                                    "perte": s["dommage"]} for s in steps])
                st.altair_chart(charts.step_bars(df, "étape", "perte", "panne ajoutée",
                                                 "trafic perdu", height=200),
                                width="stretch")

    # --- comparaison des méthodes ---
    with tab_cmp:
        sig = (tuple(topo.edges),
               tuple(sorted(traffic.demands.items())) if traffic else (),
               res["k"], tuple(res["kinds"]), res["budget"], res["evaluator"])
        if ss.get("cmp_sig") != sig:
            with st.spinner("Comparaison des méthodes…"):
                ss.comparison = engine.compare_methods(
                    topo, traffic, res["k"], res["kinds"], res["budget"], res["evaluator"])
                ss.cmp_sig = sig
        comp = ss.get("comparison") or {}
        if comp:
            df = pd.DataFrame([{"méthode": _nom(m), "perte": v["damage"], "MLU": v["mlu"],
                                "évaluations": v["evals"], "temps (s)": v["temps"]}
                               for m, v in comp.items()])
            st.altair_chart(charts.ranked_bars(
                df, "méthode", "perte", highlight={"GNN v3"}, value_title="pire trafic perdu",
                tooltip_extra=[alt.Tooltip("évaluations:Q"), alt.Tooltip("MLU:Q", format=".2f")]),
                width="stretch")
            st.dataframe(df.style.format({"perte": "{:.0%}", "MLU": "{:.2f}",
                                          "temps (s)": "{:.2f}"}),
                         width="stretch", hide_index=True)
            st.caption("Évaluations = appels réels à l'évaluateur (coût de l'attaque). "
                       "Hybride = meilleur des autres, coût cumulé.")

    # --- profil N-1 … N-4 ---
    with tab_prof:
        st.caption("Pire trafic perdu trouvé quand 1, 2, 3 puis 4 liens tombent ensemble "
                   "(meilleur du glouton et du GNN v3).")
        psig = (tuple(topo.edges), tuple(sorted(traffic.demands.items())) if traffic else ())
        if ss.get("prof_sig") != psig:
            if st.button("Calculer le profil N-1 … N-4"):
                with st.spinner("Calcul du profil…"):
                    ss.profil = engine.profil_resilience(topo, traffic)
                    ss.prof_sig = psig
                st.rerun()
        else:
            df = pd.DataFrame(ss.profil)
            st.altair_chart(charts.step_bars(
                df, "k", "dommage", "critère", "pire trafic perdu", highlight_last=False,
                tooltip_extra=[alt.Tooltip("scénario:N")]), width="stretch")

    # --- éléments critiques ---
    with tab_crit:
        crit_sig = (tuple(topo.edges),
                    tuple(sorted(traffic.demands.items())) if traffic else ())
        if ss.get("crit_sig") != crit_sig:
            ss.crit = engine.criticite(topo, traffic)
            ss.crit_sig = crit_sig
        df = pd.DataFrame(ss.crit[:15])
        top3 = set(df["element"].head(3)) if not df.empty and df["dommage"].max() > 0 else set()
        st.altair_chart(charts.ranked_bars(df, "element", "dommage", highlight=top3,
                                           value_title="trafic perdu (panne seule)"),
                        width="stretch")
        st.caption(f"Les {len(df)} éléments les plus critiques en panne simple (N-1), "
                   "les trois premiers mis en avant.")


# ================================================================== Defense
def defense(ss):
    ui.page_header("DURCISSEMENT", "Renforcer le réseau",
                   "Choisissez où ajouter de la capacité ou des liens pour résister à k pannes.")
    topo = ss.get("network")
    traffic = ss.get("traffic")
    if topo is None:
        ui.empty_state("Chargez d'abord un réseau dans <b>Réseau</b>.")
        st.write("")
        _goto(ss, "Network", "→ Réseau")
        return

    c1, c2, c3 = st.columns(3)
    with c1:
        pmax = max(1, min(len(topo.edges), 4))
        k = st.slider("k à protéger (N-k)", 1, pmax, min(2, pmax), help=ui.tip("k"))
    with c2:
        budget = st.slider("Budget de renforcement", 1, 6, 3,
                           help="Nombre de renforcements : +5 de capacité sur un lien, "
                                "ou un nouveau lien de capacité 5.")
    with c3:
        methode = st.selectbox("Défenseur", engine.DEFENSEURS,
                               help="Robuste (MILP) : boucle attaquant-défenseur ; le MILP "
                                    "choisit tous les renforcements ensemble contre tous les "
                                    "scénarios trouvés ; résultat certifié si l'attaque finale "
                                    "est exhaustive. Glouton : un renforcement à la fois.")
    if methode == "Robuste (MILP)" and len(topo.nodes) > 20:
        st.warning("Réseau de plus de 20 nœuds : le MILP robuste peut prendre plusieurs minutes.")

    if st.button("Calculer le durcissement", type="primary"):
        try:
            with st.status("Optimisation du durcissement…", expanded=False) as status:
                ss.defense_res = engine.durcir(topo, traffic, k, ["link"], budget, "Fast ECMP",
                                               methode=methode)
                status.update(label="Durcissement calculé", state="complete")
        except Exception as e:
            st.error(f"Erreur : {e}")
            return

    res = ss.get("defense_res")
    if res:
        m = st.columns(4)
        ui.kpi(m[0], f"{res['avant']:.0%}", "pire perte avant")
        ui.kpi(m[1], f"{res['apres']:.0%}", "pire perte après")
        ui.kpi(m[2], f"−{(res['avant'] - res['apres']):.0%}", "réduction")
        ui.kpi(m[3], "certifié" if res.get("certified") else "estimé", "garantie",
               "toutes les k-pannes testées" if res.get("certified") else "selon l'attaquant")
        st.caption(f"Défenseur {res.get('methode', '—')} · évaluateur {res.get('evaluateur', '—')}"
                   f" · {ui.tip('Certifié') if res.get('certified') else ''}")

        p1, p2 = st.columns([1, 1.3])
        with p1:
            st.markdown("<div class='section-title'>Plan de renforcement</div>",
                        unsafe_allow_html=True)
            if res["plan"]:
                for i, d in enumerate(res["plan"], 1):
                    st.markdown(f"{i}. {d}")
            else:
                st.write("Aucun renforcement trouvé (réseau déjà résilient à ce k, "
                         "ou aucun renforcement n'améliore).")
        with p2:
            if res.get("history"):
                st.markdown("<div class='section-title'>Boucle attaquant ↔ défenseur</div>",
                            unsafe_allow_html=True)
                h = pd.DataFrame(res["history"])
                df = pd.concat([
                    pd.DataFrame({"itération": h["iteration"], "perte": h["milp_worst"],
                                  "série": "prévu par le MILP"}),
                    pd.DataFrame({"itération": h["iteration"], "perte": h["attack_worst"],
                                  "série": "trouvé par l'attaquant"})])
                st.altair_chart(charts.two_lines(df, "itération", "perte", "série",
                                                 "itération", "pire perte", height=210),
                                width="stretch")
                st.caption("Le défenseur s'arrête quand l'attaquant ne trouve plus rien de "
                           "pire que ce que le MILP a prévu.")

        g1, g2 = st.columns(2)
        with g1:
            st.markdown("**Avant**")
            ui.graph(engine.graphe_html(topo, height=360), 375)
        with g2:
            st.markdown("**Après renforcement**")
            ui.graph(engine.graphe_html(res["reinforced"], height=360,
                                               added=res.get("new_edges", ()),
                                               upgraded=res.get("upgraded", ())), 375)
        ui.legend([("lien renforcé ou ajouté", engine.RENFORT), ("lien existant", "#b9c0ca")])
        st.caption("Nouveaux liens en pointillés verts.")



# ================================================================== Network
def network(ss):
    ui.page_header("CONFIGURATION", "Votre réseau", "Construisez une topologie, importez un CSV ou démarrez avec un exemple.")
    mode = st.radio("mode", ["Construire", "Importer un CSV", "Exemple"],
                    horizontal=True, label_visibility="collapsed")
    if mode == "Construire":
        _network_build(ss)
    elif mode == "Importer un CSV":
        _network_import(ss)
    else:
        _network_exemple(ss)


def _network_exemple(ss):
    st.caption("Un réseau d'exemple prêt à analyser (5 nœuds, 6 liens, 3 demandes).")
    links, demands, _e, _w = netio.parse_unified(netio.CSV_MODELE)
    _preview_and_use(ss, links, demands, "Exemple")


def _network_build(ss):
    st.caption("Définissez les liens et les demandes de trafic. L'aperçu se met à jour en direct.")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Liens**")
        ss.setdefault("ed_links", pd.DataFrame([
            {"source": 0, "target": 1, "capacity": 10.0, "weight": 1.0},
            {"source": 0, "target": 2, "capacity": 10.0, "weight": 1.0},
            {"source": 1, "target": 2, "capacity": 8.0, "weight": 1.0},
        ]))
        links_df = st.data_editor(
            ss.ed_links, num_rows="dynamic", key="ed_links_w", width="stretch",
            column_config={
                "source": st.column_config.NumberColumn("source", step=1),
                "target": st.column_config.NumberColumn("cible", step=1),
                "capacity": st.column_config.NumberColumn("capacité", step=1.0, min_value=0.0),
                "weight": st.column_config.NumberColumn("poids", step=1.0, min_value=0.0),
            })
    with c2:
        st.markdown("**Demandes de trafic**")
        ss.setdefault("ed_dem", pd.DataFrame([
            {"source": 0, "target": 2, "demand": 3.0},
            {"source": 1, "target": 2, "demand": 2.0},
        ]))
        dem_df = st.data_editor(
            ss.ed_dem, num_rows="dynamic", key="ed_dem_w", width="stretch",
            column_config={
                "source": st.column_config.NumberColumn("source", step=1),
                "target": st.column_config.NumberColumn("cible", step=1),
                "demand": st.column_config.NumberColumn("demande", step=1.0, min_value=0.0),
            })

    links = netio.rows_to_links(links_df.to_dict("records"))
    demands = netio.rows_to_demands(dem_df.to_dict("records"))

    node_set = {n for (u, v, _c, _w) in links for n in (u, v)}
    orphelins = sorted({n for (s, t, _d) in demands for n in (s, t) if n not in node_set})
    if orphelins:
        st.warning(f"Demandes référençant des nœuds sans lien : {orphelins} "
                   "— ces nœuds n'existent pas dans la topologie.")

    _preview_and_use(ss, links, demands, "Mon réseau")


def _network_import(ss):
    st.info("**Format attendu** — CSV à 6 colonnes : `type, source, target, capacity, weight, demand`. "
            "Deux types de lignes : **link** (source, target, capacity, weight requis) et "
            "**demand** (source, target, demand requis).")
    st.download_button("Télécharger un exemple CSV", netio.CSV_MODELE,
                       "exemple_reseau.csv", "text/csv")
    up = st.file_uploader("Déposez votre fichier CSV (glisser-déposer ou parcourir)", type="csv")
    if up is None:
        return

    text = up.getvalue().decode("utf-8", errors="replace")
    links, demands, errors, warnings = netio.parse_unified(text)

    if errors:
        st.error("**Fichier invalide** — corrigez les points suivants puis réimportez :")
        for e in errors[:12]:
            st.markdown(f"- {e}")
    for w in warnings[:8]:
        st.warning(w)

    cols = st.columns(2)
    if links:
        cols[0].markdown("**Aperçu — liens**")
        cols[0].dataframe(pd.DataFrame(links, columns=["source", "cible", "capacité", "poids"]),
                          width="stretch", hide_index=True)
    if demands:
        cols[1].markdown("**Aperçu — demandes**")
        cols[1].dataframe(pd.DataFrame(demands, columns=["source", "cible", "demande"]),
                          width="stretch", hide_index=True)

    if not errors and links:
        st.divider()
        _preview_and_use(ss, links, demands, up.name.rsplit(".", 1)[0])


def _preview_and_use(ss, links, demands, nom):
    if not links:
        ui.empty_state("Ajoutez au moins un lien valide pour visualiser le réseau.")
        return
    topo, traffic = netio.to_network(links, demands, nom)

    st.markdown("**Aperçu du réseau**")
    ui.graph(engine.graphe_html(topo, height=420), 435)
    m = st.columns(4)
    ui.kpi(m[0], len(topo.nodes), "nœuds")
    ui.kpi(m[1], len(topo.edges), "liens")
    ui.kpi(m[2], len(demands), "demandes")
    ui.kpi(m[3], f"{sum(topo.capacity.values()):g}", "capacité totale")

    if not demands:
        st.warning("Aucune demande de trafic : l'analyse ne pourra montrer aucun dommage. "
                   "Ajoutez au moins une demande.")
    st.write("")
    if st.button("Utiliser ce réseau →", type="primary"):
        ss.network = topo
        ss.traffic = traffic
        ss.last_analysis = None
        ss.defense_res = None
        ss.page = "Overview"
        st.rerun()



# ================================================================== History
def history(ss):
    ui.page_header("SUIVI", "Historique", "Retrouvez et comparez les analyses réalisées dans cette session.")
    df = hist.charger(ss.user["id"])
    if df.empty:
        ui.empty_state("Aucune analyse enregistrée.<br>Lancez une analyse dans <b>Analysis</b>.")
        st.write("")
        _goto(ss, "Analysis", "→ Analysis")
        return

    cols_aff = ["date", "reseau", "noeuds", "liens", "k", "methode", "evaluateur",
                "damage", "mlu", "verdict", "temps_s"]
    st.dataframe(df[cols_aff], width="stretch", hide_index=True)
    st.download_button("Exporter en CSV", df.to_csv(index=False).encode("utf-8"),
                       "historique_analyses.csv", "text/csv")

    st.divider()
    st.markdown("**Comparer des analyses**")
    labels = [f"{r.date} · {r.reseau} · {r.methode} · k={r.k} · dmg {r.damage:.0%}"
              for r in df.itertuples()]
    sel = st.multiselect("Sélectionnez des analyses à comparer", range(len(labels)),
                         format_func=lambda i: labels[i])
    if sel:
        sub = df.iloc[sel].copy()
        sub.index = [labels[i] for i in sel]
        cmp = pd.DataFrame({"analyse": [f"{r.date} · {r.methode} · k={r.k}" for r in sub.itertuples()],
                            "perte": sub["damage"].values, "MLU": sub["mlu"].values})
        st.altair_chart(charts.ranked_bars(cmp, "analyse", "perte", value_title="trafic perdu",
                                           tooltip_extra=[alt.Tooltip("MLU:Q", format=".2f")]),
                        width="stretch")
        st.dataframe(
            sub[["reseau", "k", "methode", "evaluateur", "damage", "mlu", "elements", "temps_s"]],
            width="stretch",
        )
    else:
        st.caption("Choisissez au moins une analyse pour la comparaison.")
