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


def run_analysis(topo, traffic, k, kinds, budget, method, evaluator_name, n_top=8,
                 progress=None) -> dict:
    # progress(message) : callback optionnel pour afficher l'avancement (st.status)
    say = progress or (lambda _m: None)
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
        say("Attaque aléatoire…")
        cands = {"random": random_attack(topo, traffic, fm, ev, n_trials=min(int(budget), 500))}
        say("Attaque gloutonne…")
        cands["greedy"] = greedy_attack(topo, traffic, fm, ev)
        pol = charger_gnn()
        if pol is not None:
            from resilience.rl.search import gnn_search_attack
            if tuple(kinds) == ("link",):           # le GNN ne gère que les pannes de liens
                say("Attaque GNN + recherche en faisceau…")
                cands["gnn"] = gnn_search_attack(pol, topo, traffic, fm, ev)
        source = max(cands, key=lambda n: _severity(cands[n]))
        best = cands[source]
    else:
        raise ValueError(f"Méthode inconnue : {method}")
    dt = time.perf_counter() - t0

    say("Classement des scénarios les plus dommageables…")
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
    # pire dommage/MLU, appels à l'évaluateur et temps de chaque méthode (même config).
    # Hybrid = meilleur des autres : on ne relance pas les attaques.
    from resilience.evaluation.counting import CountingEvaluator
    fm = _fm(k, kinds, budget)
    out = {}
    runs = [("Random", lambda ev: random_attack(topo, traffic, fm, ev,
                                                n_trials=min(int(budget), 500))),
            ("Greedy", lambda ev: greedy_attack(topo, traffic, fm, ev))]
    pol = charger_gnn()
    if pol is not None and tuple(kinds) == ("link",):
        from resilience.rl.search import gnn_search_attack
        runs.append(("GNN", lambda ev: gnn_search_attack(pol, topo, traffic, fm, ev)))
    for name, fn in runs:
        ev = CountingEvaluator(_evaluator(evaluator_name))
        t0 = time.perf_counter()
        try:
            r = fn(ev)
        except Exception:
            continue
        out[name] = {"damage": r.damage, "mlu": r.mlu, "evals": ev.calls,
                     "temps": time.perf_counter() - t0}
    if out:
        best = max(out, key=lambda n: (out[n]["damage"], out[n]["mlu"]))
        out["Hybrid"] = {**out[best], "evals": sum(v["evals"] for v in out.values()),
                         "temps": sum(v["temps"] for v in out.values())}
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
DEFENSEURS = ["Robuste (MILP)", "Glouton"]


def durcir(topo, traffic, k, kinds, budget, evaluator_name,
           delta=5.0, new_link_cap=5.0, methode="Robuste (MILP)") -> dict:
    fm = _fm(k, kinds, 5000)
    if methode == "Robuste (MILP)":
        # boucle attaquant <-> défenseur ; dommage en routage optimal (flot exact)
        from resilience.defense.robust import robust_defense
        if tuple(kinds) != ("link",):
            raise ValueError("Le défenseur robuste prend en charge les pannes de liens uniquement.")
        res = robust_defense(topo, traffic, fm, budget=int(budget), delta=delta,
                             new_link_cap=new_link_cap, policy=charger_gnn())
        return {"avant": res.worst_before, "apres": res.worst_after,
                "plan": [r.describe() for r in res.plan], "reinforced": res.reinforced,
                "new_edges": [r.edge for r in res.plan if r.kind == "new_link"],
                "upgraded": [r.edge for r in res.plan if r.kind == "capacity"],
                "certified": res.certified, "history": res.history,
                "methode": methode, "evaluateur": "Exact Flow", "secondes": res.seconds}
    # plan de renforcement glouton : réduit le pire dommage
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
            "plan": [r.describe() for r in plan], "reinforced": topo2,
            "new_edges": [r.edge for r in plan if r.kind == "new_link"],
            "upgraded": [r.edge for r in plan if r.kind == "capacity"],
            "certified": False, "history": [], "methode": methode,
            "evaluateur": evaluator_name}


# --------------------------------------------------------------- graphe
import re as _re

# charge des liens : rampe séquentielle bleue (clair -> foncé), saturation = rouge « critique »
UTIL_STEPS = [(0.25, "#b6d5f8"), (0.50, "#84b9f3"), (0.75, "#338ced"), (1.0 + 1e-9, "#1b64be")]
SATURE = "#dc3c3d"
EN_PANNE = "#3a3f45"
RENFORT = "#1D9E75"
LEGENDE_CHARGE = [("< 25 %", "#b6d5f8"), ("25–50 %", "#84b9f3"), ("50–75 %", "#338ced"),
                  ("75–100 %", "#1b64be"), ("saturé > 100 %", SATURE), ("en panne", EN_PANNE)]


def _util_color(u: float) -> str:
    for bound, c in UTIL_STEPS:
        if u <= bound:
            return c
    return SATURE


def link_utilisation(topo, traffic, elems=()) -> dict[int, tuple[float, float]]:
    """Charge ECMP de chaque lien survivant après la panne de `elems` : idx -> (charge, util)."""
    from resilience.evaluation.fast_ecmp import ecmp_route
    if not traffic:
        return {}
    r = ecmp_route(topo, traffic, Scenario(frozenset(elems)))
    out = {}
    for i, e in enumerate(topo.edges):
        load = r.load.get(i, 0.0)
        out[i] = (load, load / topo.capacity[e] if topo.capacity[e] > 0 else 0.0)
    return out


def graphe_html(topo, highlight=(), height: int = 520, labels=None,
                added=(), upgraded=(), utilisation=None) -> str:
    """Graphe interactif (vis.js embarqué : fonctionne sans internet).
    highlight : éléments en panne (« l:i », « n:x ») -> gris foncé pointillé ;
    utilisation : {idx: (charge, util)} -> couleur et épaisseur selon la charge ;
    added / upgraded : nouveaux liens (pointillés verts) / liens renforcés (verts)."""
    hl = set(highlight)
    labels = labels or {}
    added, upgraded = set(added), set(upgraded)
    failed_nodes = {int(e.split(":")[1]) for e in hl if e.startswith("n:")}
    net = Network(height=f"{height}px", width="100%", bgcolor="#f7f8fa",
                  font_color="#1b1f24", cdn_resources="in_line")
    for n in topo.nodes:
        down = n in failed_nodes
        net.add_node(int(n), label=str(labels.get(n, n)), shape="dot",
                     color={"background": "#ffffff" if down else "#0E6E8C",
                            "border": EN_PANNE if down else "#0b5870"},
                     size=17, title=f"nœud {n}" + (" · en panne" if down else ""))
    for i, (u, v) in enumerate(topo.edges):
        cap = topo.capacity[(u, v)]
        down = f"l:{i}" in hl or u in failed_nodes or v in failed_nodes
        tip = f"l:{i} · {u}–{v} · capacité {cap:g} · poids {topo.weight[(u, v)]:g}"
        if down:
            color, width, dashes = EN_PANNE, 3, [6, 6]
            tip += " · EN PANNE"
        elif (u, v) in added or (u, v) in upgraded:
            color, width, dashes = RENFORT, 5, (u, v) in added
            tip += " · nouveau lien" if (u, v) in added else " · capacité renforcée"
        elif utilisation is not None:
            load, util = utilisation.get(i, (0.0, 0.0))
            color, width, dashes = _util_color(util), 2 + 5 * min(util, 1.5) / 1.5, False
            tip += f" · charge {load:.1f} ({util:.0%})" + (" · SATURÉ" if util > 1 else "")
        else:
            color, width, dashes = "#b9c0ca", 2, False
        net.add_edge(int(u), int(v), color=color, width=width, dashes=dashes, title=tip)
    net.set_options(
        '{"nodes":{"borderWidth":2,'
        '"font":{"size":20,"face":"Segoe UI, system-ui, sans-serif","color":"#0b2530",'
        '"strokeWidth":5,"strokeColor":"#ffffff"}},'
        '"edges":{"smooth":false},'
        '"interaction":{"hover":true,"tooltipDelay":80},'
        '"physics":{"barnesHut":{"springLength":130},"stabilization":{"iterations":150}}}'
    )
    html = net.generate_html(notebook=False)
    # pyvis ajoute Bootstrap depuis un CDN : inutile ici, et bloquant hors ligne
    html = _re.sub(r'<link[^>]+bootstrap[^>]+>', "", html)
    html = _re.sub(r'<script[^>]+bootstrap[^>]+></script>', "", html)
    html = html.replace(
        "</head>",
        "<style>html,body{margin:0;background:#f7f8fa}"
        "#mynetwork{border:1px solid #e6e8ec!important;border-radius:12px;"
        "background:#f7f8fa}.card{border:0!important}</style></head>",
    )
    return html


# --------------------------------------------------------------- relecture / profil
def replay(topo, traffic, elems) -> list[dict]:
    """Rejoue un scénario panne par panne : à chaque étape, la panne du scénario qui
    aggrave le plus le dommage. -> [{étape, élément, dommage, mlu}]"""
    rest, done, steps = list(elems), [], []
    while rest:
        best = max(rest, key=lambda e: (lambda r: (r.damage, r.mlu))(
            EVAL.evaluate(topo, traffic, Scenario(frozenset(done + [e])))))
        done.append(best); rest.remove(best)
        r = EVAL.evaluate(topo, traffic, Scenario(frozenset(done)))
        steps.append({"étape": len(done), "élément": best, "dommage": r.damage, "mlu": r.mlu})
    return steps


def profil_resilience(topo, traffic, kmax: int = 4) -> list[dict]:
    """Pire dommage trouvé pour k = 1..kmax (meilleur de glouton et GNN) : N-1, N-2, …"""
    pol = charger_gnn()
    out = []
    for k in range(1, min(kmax, len(topo.edges)) + 1):
        fm = _fm(k)
        cands = [greedy_attack(topo, traffic, fm, EVAL)]
        if pol is not None:
            from resilience.rl.search import gnn_search_attack
            cands.append(gnn_search_attack(pol, topo, traffic, fm, EVAL))
        best = max(cands, key=lambda r: (r.damage, r.mlu))
        out.append({"k": f"N-{k}", "dommage": best.damage, "mlu": best.mlu,
                    "scénario": ", ".join(sorted(best.scenario.failed))})
    return out


# --------------------------------------------------------------- résultats des benchmarks
def benchmarks() -> dict:
    """Chiffres clés lus dans results/*.csv (produits par scripts/benchmark_*.py)."""
    import csv
    out = {}
    pa = os.path.join(ROOT, "results", "benchmark_attack.csv")
    if os.path.exists(pa):
        rows = list(csv.DictReader(open(pa, encoding="utf-8")))
        for r in rows:
            for c in ("damage", "ref", "evals", "time"):
                r[c] = float(r[c])
        a = [r for r in rows if r["part"] == "A"]
        b = [r for r in rows if r["part"] == "B"]

        def pct(rs, m):
            g = [r for r in rs if r["method"] == m and r["ref"] > 1e-9]
            return sum(r["damage"] / r["ref"] for r in g) / len(g) if g else None

        def hit(rs, m):
            g = [r for r in rs if r["method"] == m]
            return sum(r["damage"] >= r["ref"] - 1e-9 for r in g) / len(g) if g else None

        def evals(rs, m):
            g = [r for r in rs if r["method"] == m]
            return sum(r["evals"] for r in g) / len(g) if g else None

        out["attaque"] = {
            "gnn_pct_optimum": pct(a, "GNN v3"), "glouton_pct_optimum": pct(a, "Glouton"),
            "gnn_optimal": hit(a, "GNN v3"), "glouton_optimal": hit(a, "Glouton"),
            "gnn_vs_glouton_grand": pct(b, "GNN v3"),
            "evals_gnn_grand": evals(b, "GNN v3"), "evals_glouton_grand": evals(b, "Glouton"),
            "n_petits": len({r["network"] for r in a}), "n_grands": len({r["network"] for r in b}),
            "tailles": sorted({int(r["nodes"]) for r in b}),
            "table_a": [{"méthode": m, "% de l'optimum": pct(a, m), "optimum atteint": hit(a, m),
                         "évaluations": evals(a, m)}
                        for m in ("GNN v3", "Glouton", "Aléatoire", "Centralité")],
        }
    pd_ = os.path.join(ROOT, "results", "benchmark_defense.csv")
    if os.path.exists(pd_):
        rows = list(csv.DictReader(open(pd_, encoding="utf-8")))
        nets = sorted({r["network"] for r in rows})
        res = {}
        for m in dict.fromkeys(r["method"] for r in rows):
            per = {}
            for r in rows:
                if r["method"] == m:
                    per.setdefault(r["network"], []).append(float(r["worst"]))
            res[m] = sum(sum(v) / len(v) for v in per.values()) / len(per)
        out["defense"] = {"pire_moyen": res, "n": len(nets)}
    return out
