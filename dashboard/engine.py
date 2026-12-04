from __future__ import annotations
import os
import time

from pyvis.network import Network

from resilience.contracts import FailureModel, Scenario
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator
from resilience.evaluation.exact_flow import ExactFlowEvaluator
from resilience.attack.ranking import worst_scenarios
from resilience.attack.baselines import random_attack, greedy_attack
from resilience.failure.scenario import elements
from resilience.defense.reinforce import greedy_defense, worst_damage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELE_GNN = os.path.join(ROOT, "models", "attacker_gnn_v3.pt")
EVAL = FastEcmpEvaluator()
EVAL_EXACT = ExactFlowEvaluator()

METHODES = ["Greedy", "Random", "Hybrid", "GNN"]
EVALUATEURS = ["Fast ECMP", "Exact Flow"]

_GNN: dict = {}   # cache du modèle GNN chargé (évite de recharger à chaque analyse)


# --------------------------------------------------------------- utilitaires
def _fm(k, kinds=("link",), budget=5000) -> FailureModel:
    return FailureModel(k=int(k), allowed_kinds=tuple(kinds), eval_budget=int(budget))


def _evaluator(name: str):
    return EVAL_EXACT if name == "Exact Flow" else EVAL


def pool_size(topo, kinds) -> int:
    # nombre d'éléments attaquables = k maximal possible
    n = 0
    if "link" in kinds:
        n += len(topo.edges)
    if "node" in kinds:
        n += len(topo.nodes)
    if "srlg" in kinds:
        n += len(topo.srlg)
    return n


def gnn_disponible() -> bool:
    return os.path.exists(MODELE_GNN)


def charger_gnn():
    if "model" in _GNN:
        return _GNN["model"]
    if not gnn_disponible():
        return None
    try:
        from resilience.rl.policy import load_policy
        pol = load_policy(MODELE_GNN)
        _GNN["model"] = pol
        return pol
    except Exception:
        return None


# --------------------------------------------------------------- analyse
def criticite(topo, traffic) -> list[dict]:
    rows = []
    for el in elements(topo, _fm(1)):
        r = EVAL.evaluate(topo, traffic, Scenario(frozenset({el})))
        rows.append({"element": el, "dommage": r.damage})
    rows.sort(key=lambda x: x["dommage"], reverse=True)
    return rows


def run_analysis(topo, traffic, k, kinds, budget, method, evaluator_name, n_top=8) -> dict:
    fm = _fm(k, kinds, budget)
    ev = _evaluator(evaluator_name)

    t0 = time.perf_counter()
    if method == "Random":
        best = random_attack(topo, traffic, fm, ev, n_trials=min(int(budget), 500))
        source = "random"
    elif method == "Greedy":
        best = greedy_attack(topo, traffic, fm, ev)
        source = "greedy"
    elif method == "GNN":
        pol = charger_gnn()
        if pol is None:
            raise RuntimeError("Modèle GNN introuvable. Entraînez-le avec "
                               "`python -m scripts.train_gnn`.")
        from resilience.rl.search import gnn_search_attack
        best = gnn_search_attack(pol, topo, traffic, fm, ev)
        source = "gnn"
    elif method == "Hybrid":
        from resilience.attack.baselines import _severity
        cands = {
            "random": random_attack(topo, traffic, fm, ev, n_trials=min(int(budget), 500)),
            "greedy": greedy_attack(topo, traffic, fm, ev),
        }
        pol = charger_gnn()
        if pol is not None:
            from resilience.rl.search import gnn_search_attack
            if tuple(kinds) == ("link",):           # le GNN ne gère que les pannes de liens
                cands["gnn"] = gnn_search_attack(pol, topo, traffic, fm, ev)
        source = max(cands, key=lambda n: _severity(cands[n]))
        best = cands[source]
    else:
        raise ValueError(f"Méthode inconnue : {method}")
    dt = time.perf_counter() - t0

    ranking = worst_scenarios(topo, traffic, fm, ev, n_top=n_top)
    # le classement est échantillonné sur les gros réseaux : on y ajoute toujours l'attaque
    # retenue pour que la liste ne contredise jamais le KPI principal
    if best.scenario.failed and all(r.scenario != best.scenario for r in ranking):
        from resilience.attack.baselines import _severity as _sev
        ranking = sorted(ranking + [best], key=_sev, reverse=True)[:n_top]
    return {
        "method": method, "source": source, "evaluator": evaluator_name,
        "k": int(k), "kinds": list(kinds), "budget": int(budget),
        "elements": sorted(best.scenario.failed),
        "damage": float(best.damage), "mlu": float(best.mlu),
        "feasible": bool(best.feasible), "mode": best.mode,
        "resilient": best.damage <= 0.0, "exec_time": dt,
        "scenarios": [
            {"elements": sorted(r.scenario.failed), "dommage": r.damage, "mlu": r.mlu}
            for r in ranking
        ],
    }


def compare_methods(topo, traffic, k, kinds, budget, evaluator_name) -> dict:
    # pire dommage/MLU trouvé par chaque méthode (même config) — pour la comparaison
    out = {}
    methods = ["Random", "Greedy", "Hybrid"] + (["GNN"] if gnn_disponible() else [])
    for meth in methods:
        try:
            r = run_analysis(topo, traffic, k, kinds, budget, meth, evaluator_name, n_top=1)
            out[meth] = {"damage": r["damage"], "mlu": r["mlu"]}
        except Exception:
            pass
    return out


def scenario_details(topo, traffic, elems) -> dict:
    # conséquences d'un scénario : paires déconnectées, éléments encore opérationnels
    import networkx as nx
    from resilience.evaluation.base import residual_graph

    g = residual_graph(topo, Scenario(frozenset(elems)))
    failed_links = sum(1 for e in elems if e.startswith("l:"))
    failed_nodes = sum(1 for e in elems if e.startswith("n:"))
    disconnected = []
    if traffic:
        for (s, t), _d in traffic.demands.items():
            if s not in g or t not in g or not nx.has_path(g, s, t):
                disconnected.append((s, t))
    return {
        "operational_links": len(topo.edges) - failed_links,
        "operational_nodes": len(topo.nodes) - failed_nodes,
        "disconnected_pairs": disconnected,
    }


# --------------------------------------------------------------- défense
def durcir(topo, traffic, k, kinds, budget, evaluator_name,
           delta=5.0, new_link_cap=5.0) -> dict:
    # plan de renforcement glouton : réduit le pire dommage
    fm = _fm(k, kinds, 5000)
    ev = _evaluator(evaluator_name)
    if tuple(kinds) != ("link",):
        raise ValueError("La défense guidée par GNN prend en charge les pannes de liens uniquement.")
    pol = charger_gnn()
    if pol is None:
        raise RuntimeError("Modèle GNN v3 introuvable. Exécutez `python -m scripts.train_gnn`.")
    from resilience.rl.generalize import guided_gnn_attack
    attacker = lambda t, tr, failure_model, evaluator: guided_gnn_attack(
        pol, t, tr, failure_model, evaluator)
    avant = worst_damage(topo, traffic, fm, ev, attacker=attacker)
    plan, topo2, apres = greedy_defense(topo, traffic, fm, ev,
                                        budget=int(budget), delta=delta,
                                        new_link_cap=new_link_cap,
                                        attacker=attacker)
    return {"avant": avant, "apres": apres,
            "plan": [r.describe() for r in plan], "reinforced": topo2}


# --------------------------------------------------------------- graphe
def graphe_html(topo, highlight=(), height: int = 520, labels=None) -> str:
    # graphe interactif (pyvis/vis.js), thème clair ; éléments de `highlight`
    # ("l:i" liens, "n:x" nœuds) en rouge
    hl = set(highlight)
    labels = labels or {}
    failed_nodes = {int(e.split(":")[1]) for e in hl if e.startswith("n:")}
    net = Network(height=f"{height}px", width="100%", bgcolor="#f7f8fa",
                  font_color="#1b1f24", cdn_resources="remote")
    for n in topo.nodes:
        down = n in failed_nodes
        net.add_node(int(n), label=str(labels.get(n, n)),
                     color="#E24B4A" if down else "#0E6E8C", size=22 if down else 20)
    for i, (u, v) in enumerate(topo.edges):
        crit = f"l:{i}" in hl or u in failed_nodes or v in failed_nodes
        net.add_edge(int(u), int(v),
                     color="#E24B4A" if crit else "#b9c0ca",
                     width=6 if crit else 2,
                     title=f"l:{i} · capacité {topo.capacity[(u, v)]:g} · poids {topo.weight[(u, v)]:g}")
    net.set_options(
        '{"nodes":{"borderWidth":2,'
        '"font":{"size":24,"face":"monospace","color":"#0b2530",'
        '"strokeWidth":5,"strokeColor":"#ffffff"}},'
        '"edges":{"smooth":false},'
        '"physics":{"barnesHut":{"springLength":130},"stabilization":{"iterations":150}}}'
    )
    html = net.generate_html(notebook=False)
    html = html.replace(
        "</head>",
        "<style>html,body{margin:0;background:#f7f8fa}"
        "#mynetwork{border:1px solid #e6e8ec!important;border-radius:10px;"
        "background:#f7f8fa}</style></head>",
    )
    return html
