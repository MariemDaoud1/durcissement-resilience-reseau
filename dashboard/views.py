from __future__ import annotations
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from dashboard import ui, engine, netio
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
        components.html(engine.graphe_html(topo, height=360), height=375)
    with c2:
        st.markdown("**Actions**")
        _goto(ss, "Analysis", "Configurer une analyse →")
        _goto(ss, "Network", "Changer de réseau", primary=False)

    st.write("")
    ui.glossaire()
    _why_guided()


def _why_guided():
    st.divider()
    st.markdown("### Pourquoi l’attaque GNN-guidée ?")
    left, right = st.columns([1.25, 1])
    with left:
        st.markdown(
            "Le GNN classe les liens selon leur risque. La recherche vérifie les **8 liens "
            "les mieux classés** à chaque panne, puis retient celui qui augmente le plus "
            "les dégâts. Le glouton, lui, teste tous les liens disponibles à chaque étape."
        )
    with right:
        st.markdown(
            "**Benchmark indicatif**  \n"
            "Sur les simulations de 20 à 200 nœuds, l’approche guidée a été **2,3 à 9,9× "
            "plus rapide**. La qualité varie selon la taille : à 50 nœuds, elle a trouvé "
            "environ **77 %** du dommage du glouton."
        )
    st.caption("Mesure préliminaire : trois réseaux synthétiques par taille. Les ratios élevés "
               "sur certains grands réseaux viennent aussi d’un dommage glouton faible.")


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
            ss.ed_links, num_rows="dynamic", key="ed_links_w", use_container_width=True,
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
            ss.ed_dem, num_rows="dynamic", key="ed_dem_w", use_container_width=True,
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
                          use_container_width=True, hide_index=True)
    if demands:
        cols[1].markdown("**Aperçu — demandes**")
        cols[1].dataframe(pd.DataFrame(demands, columns=["source", "cible", "demande"]),
                          use_container_width=True, hide_index=True)

    if not errors and links:
        st.divider()
        _preview_and_use(ss, links, demands, up.name.rsplit(".", 1)[0])


def _preview_and_use(ss, links, demands, nom):
    if not links:
        ui.empty_state("Ajoutez au moins un lien valide pour visualiser le réseau.")
        return
    topo, traffic = netio.to_network(links, demands, nom)

    st.markdown("**Aperçu du réseau**")
    components.html(engine.graphe_html(topo, height=420), height=435)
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


# ================================================================== Analysis
def analysis(ss):
    ui.page_header("ÉVALUATION", "Analyser les pannes", "Comparez les stratégies d’attaque et mesurez leur impact sur le trafic.")
    topo = ss.get("network")
    if topo is None:
        ui.empty_state("Chargez d'abord un réseau dans <b>Network</b>.")
        st.write("")
        _goto(ss, "Network", "→ Network")
        return
    traffic = ss.get("traffic")

    st.caption("Configurez le modèle de défaillance et la stratégie, puis lancez l'analyse.")
    c1, c2 = st.columns(2)
    with c1:
        type_opts = ["link", "node"] + (["srlg"] if topo.srlg else [])
        kinds = st.multiselect("Types attaquables", type_opts, default=["link"],
                               help=ui.tip("SRLG"))
        pool = engine.pool_size(topo, kinds)
        if not kinds or pool == 0:
            st.error("Sélectionnez au moins un type d'élément attaquable.")
            return
        # k va de 1 au nombre total d'éléments attaquables
        k = st.slider("k — pannes simultanées", 1, pool, min(2, pool), help=ui.tip("k"))
        st.caption(f"Jusqu'à {pool} élément(s) attaquable(s) pour ce réseau.")
        budget = st.number_input("Budget d'évaluation", 100, 1_000_000, 5000, step=100,
                                 help="Nombre maximal d'appels à l'évaluateur (borne le coût "
                                      "quand les combinaisons sont trop nombreuses).")
    with c2:
        # par défaut : Hybrid teste toutes les méthodes et garde l'attaque optimale
        method = st.selectbox("Méthode d'attaque", engine.METHODES,
                              index=engine.METHODES.index("Hybrid"),
                              help="Hybrid : teste toutes les méthodes et garde la pire attaque "
                                   "(optimale). Random / Greedy / GNN : une seule stratégie.")
        evaluator = st.selectbox("Évaluateur", engine.EVALUATEURS,
                                 help="Fast ECMP : plus courts chemins (rapide, majorant). "
                                      "Exact Flow : flot optimal (exact, plus lent).")
        if method == "Hybrid":
            if engine.gnn_disponible():
                st.caption("Teste Random + Greedy + GNN (modèle entraîné) et garde "
                           "l'attaque la plus dommageable.")
            else:
                st.caption("Teste Random + Greedy et garde l'attaque la plus dommageable "
                           "(modèle GNN non entraîné).")
        elif method == "GNN" and not engine.gnn_disponible():
            st.warning("Modèle GNN non entraîné (`python -m scripts.train_gnn`).")

    from math import comb
    if pool > 14 and comb(pool, min(k, pool)) > budget:
        st.caption("Beaucoup de combinaisons : le classement des scénarios sera "
                   "échantillonné (borné par le budget), les attaques restent exactes.")

    disabled = method == "GNN" and not engine.gnn_disponible()
    if st.button("Run Analysis", type="primary", disabled=disabled):
        try:
            with st.spinner("Analyse en cours…"):
                res = engine.run_analysis(topo, traffic, k, kinds, budget, method, evaluator)
        except Exception as e:
            st.error(f"Erreur du backend : {e}")
            return
        ss.last_analysis = res
        hist.enregistrer(ss.user["id"], topo, res)
        st.success("Analyse terminée.")
        st.rerun()

    res = ss.get("last_analysis")
    if res:
        st.divider()
        st.markdown("**Dernier résultat**")
        m = st.columns(5)
        ui.kpi(m[0], f"{res['damage']:.0%}", "damage")
        ui.kpi(m[1], f"{res['mlu']:.2f}", "mlu")
        ui.kpi(m[2], len(res["elements"]), "éléments attaqués")
        ui.kpi(m[3], "oui" if res["feasible"] else "non", "faisable sous attaque")
        ui.kpi(m[4], f"{res['exec_time'] * 1000:.0f} ms", "temps")
        gagnante = f" (meilleure : {res['source']})" if res["method"] == "Hybrid" else ""
        st.caption(f"Méthode {res['method']}{gagnante} · évaluateur {res['evaluator']} · "
                   f"scénario : {', '.join(res['elements']) or '—'}")
        _goto(ss, "Results", "Voir les résultats détaillés →")


# ================================================================== Results
def results(ss):
    ui.page_header("RAPPORT", "Résultats de l’analyse", "Explorez les dommages, les liens critiques et les scénarios trouvés.")
    res = ss.get("last_analysis")
    topo = ss.get("network")
    traffic = ss.get("traffic")
    if res is None or topo is None:
        ui.empty_state("Aucun résultat. Lancez une analyse dans <b>Analysis</b>.")
        st.write("")
        _goto(ss, "Analysis", "→ Analysis")
        return

    # --- indicateurs principaux ---
    m = st.columns(6)
    ui.kpi(m[0], f"{res['damage']:.0%}", "damage")
    ui.kpi(m[1], f"{res['mlu']:.2f}", "mlu")
    ui.kpi(m[2], len(res["elements"]), "éléments attaqués")
    ui.kpi(m[3], "oui" if res["feasible"] else "non", "faisable sous attaque")
    ui.kpi(m[4], res["method"], "méthode")
    ui.kpi(m[5], f"{res['exec_time'] * 1000:.0f} ms", "temps")
    st.caption(f"Damage — {ui.tip('Damage')}   ·   MLU — {ui.tip('MLU')}")

    st.divider()
    # --- comparaison des méthodes ---
    st.markdown("**Comparaison des méthodes**")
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
        dfc = pd.DataFrame(comp).T
        disp = pd.DataFrame({
            "méthode": dfc.index,
            "damage": [f"{v:.0%}" for v in dfc["damage"]],
            "mlu": [f"{v:.2f}" for v in dfc["mlu"]],
        })
        st.dataframe(disp, use_container_width=True, hide_index=True)
        cc1, cc2 = st.columns(2)
        cc1.caption("Damage par méthode")
        cc1.bar_chart(dfc["damage"])
        cc2.caption("MLU par méthode")
        cc2.bar_chart(dfc["mlu"])

    st.divider()
    # --- scénarios + détails + topologie après défaillance ---
    st.markdown("**Scénarios les plus dommageables**")
    if res["scenarios"]:
        labels = [f"#{i + 1} · {', '.join(s['elements'])} · dmg {s['dommage']:.0%} · mlu {s['mlu']:.2f}"
                  for i, s in enumerate(res["scenarios"])]
        idx = st.selectbox("Sélectionnez un scénario", range(len(labels)),
                           format_func=lambda i: labels[i])
        sc = res["scenarios"][idx]
        g1, g2 = st.columns([2, 1])
        with g1:
            st.caption("Topologie après défaillance — éléments touchés en rouge")
            components.html(engine.graphe_html(topo, highlight=sc["elements"], height=380),
                            height=395)
        with g2:
            det = engine.scenario_details(topo, traffic, sc["elements"])
            total = traffic.total if traffic else 0.0
            st.markdown("**Détails**")
            st.markdown(
                f"- éléments : `{', '.join(sc['elements']) or '—'}`\n"
                f"- damage : **{sc['dommage']:.0%}**\n"
                f"- MLU : **{sc['mlu']:.2f}**\n"
                f"- trafic perdu : **{sc['dommage'] * total:.1f}** / {total:.1f}\n"
                f"- paires déconnectées : **{len(det['disconnected_pairs'])}**\n"
                f"- liens opérationnels : {det['operational_links']}/{len(topo.edges)}\n"
                f"- nœuds opérationnels : {det['operational_nodes']}/{len(topo.nodes)}"
            )
            if det["disconnected_pairs"]:
                st.caption("Déconnectées : "
                           + ", ".join(f"{s}→{t}" for s, t in det["disconnected_pairs"][:8]))
    else:
        st.write("Aucun scénario (k > nombre d'éléments).")

    st.divider()
    # --- éléments critiques ---
    st.markdown("**Éléments critiques (panne simple)**")
    crit_sig = (tuple(topo.edges),
                tuple(sorted(traffic.demands.items())) if traffic else ())
    if ss.get("crit_sig") != crit_sig:
        ss.crit = engine.criticite(topo, traffic)
        ss.crit_sig = crit_sig
    st.bar_chart(pd.DataFrame(ss.crit).set_index("element")["dommage"])
    st.caption("Dommage provoqué par la panne simple de chaque élément.")


# ================================================================== History
def defense(ss):
    ui.page_header("DURCISSEMENT", "Renforcer le réseau", "Testez des ajouts de capacité et de liens contre les pannes trouvées par le GNN-guidé.")
    st.info("Le dommage affiché est celui trouvé par l’attaque GNN-guidée ; il ne certifie pas le pire scénario global.")
    topo = ss.get("network")
    traffic = ss.get("traffic")
    if topo is None:
        ui.empty_state("Chargez d'abord un réseau dans <b>Network</b>.")
        st.write("")
        _goto(ss, "Network", "→ Network")
        return

    st.caption("Durcissement : plan de renforcement pour réduire le pire dommage "
               "(ajout de capacité ou de liens de redondance).")
    c1, c2 = st.columns(2)
    with c1:
        pmax = max(1, len(topo.edges))
        k = st.slider("k à protéger (N-k)", 1, pmax, min(2, pmax), help=ui.tip("k"))
    with c2:
        budget = st.slider("Budget de renforcement", 1, 6, 3,
                           help="Nombre de renforcements à appliquer.")

    if st.button("Calculer le durcissement", type="primary"):
        try:
            with st.spinner("Optimisation du durcissement…"):
                ss.defense_res = engine.durcir(topo, traffic, k, ["link"], budget, "Fast ECMP")
        except Exception as e:
            st.error(f"Erreur : {e}")
            return

    res = ss.get("defense_res")
    if res:
        m = st.columns(3)
        ui.kpi(m[0], f"{res['avant']:.0%}", "dommage avant")
        ui.kpi(m[1], f"{res['apres']:.0%}", "dommage après")
        ui.kpi(m[2], f"−{(res['avant'] - res['apres']):.0%}", "réduction")
        st.markdown("**Plan de renforcement**")
        if res["plan"]:
            for i, d in enumerate(res["plan"], 1):
                st.write(f"{i}. {d}")
        else:
            st.write("Aucun renforcement trouvé (réseau déjà résilient à ce k, "
                     "ou aucun renforcement n'améliore).")
        st.markdown("**Topologie renforcée**")
        components.html(engine.graphe_html(res["reinforced"], height=380), height=395)
        st.caption("Réseau après application du plan de renforcement.")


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
    st.dataframe(df[cols_aff], use_container_width=True, hide_index=True)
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
        cc1, cc2 = st.columns(2)
        cc1.caption("Damage par analyse")
        cc1.bar_chart(sub["damage"])
        cc2.caption("MLU par analyse")
        cc2.bar_chart(sub["mlu"])
        st.dataframe(
            sub[["reseau", "k", "methode", "evaluateur", "damage", "mlu", "elements", "temps_s"]],
            use_container_width=True,
        )
    else:
        st.caption("Choisissez au moins une analyse pour la comparaison.")
