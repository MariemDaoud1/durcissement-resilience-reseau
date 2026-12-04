"""Défenseur robuste : boucle attaquant <-> défenseur (« double oracle ») avec un MILP.

    pool <- {pire scénario du réseau initial}
    répéter :
        DÉFENSEUR (MILP) : choisit, sous budget, des modules de capacité et de nouveaux liens
                           qui minimisent la PIRE perte de trafic sur tous les scénarios du pool
                           (routage optimal = flot multi-commodités exact) ;
        ATTAQUANT        : attaque le réseau renforcé ; s'il trouve un scénario pire que ce
                           que le MILP a prévu, on l'ajoute au pool ;
    jusqu'à ce que l'attaquant ne casse plus le plan.

À la fin, sur les réseaux de taille raisonnable, l'attaquant est EXHAUSTIF : le plan est alors
certifié (aucun scénario de k pannes ne fait pire que la valeur annoncée).
"""
from __future__ import annotations
import itertools
import time
from dataclasses import dataclass, field, replace
from math import comb

import networkx as nx
import pulp

from resilience.contracts import Topology, TrafficMatrix, FailureModel, Scenario, Edge
from resilience.defense.reinforce import Reinforcement, apply_reinforcement, _norm
from resilience.evaluation.exact_flow import ExactFlowEvaluator, lp_solver


# ------------------------------------------------------------------ oracle d'attaque exact
def _link_set(topo: Topology, scenario: Scenario) -> frozenset[Edge]:
    return frozenset(topo.edges[int(e.split(":")[1])] for e in scenario.failed if e.startswith("l:"))


def _scenario(topo: Topology, links: frozenset[Edge]) -> Scenario:
    pos = {e: i for i, e in enumerate(topo.edges)}
    return Scenario(frozenset(f"l:{pos[e]}" for e in links if e in pos))


def exact_attack(topo, traffic, fm, policy=None, exhaustive_limit: int = 600,
                 evaluator=None, top: list | None = None):
    """Pire scénario de k pannes de liens, évalué en routage OPTIMAL (exact).
    Exhaustif (certifié) si C(|E|, k) <= exhaustive_limit, sinon candidats proposés par le
    GNN v3 + glouton (évaluateur rapide) puis re-mesurés exactement. -> (résultat, certifié)"""
    ex = evaluator or ExactFlowEvaluator()
    E = len(topo.edges)
    k = min(fm.k, E)
    if comb(E, k) <= exhaustive_limit:
        allr = [ex.evaluate(topo, traffic, Scenario(frozenset(f"l:{i}" for i in c)))
                for c in itertools.combinations(range(E), k)]
        allr.sort(key=lambda r: (r.damage, r.mlu), reverse=True)
        if top is not None:                 # renvoie aussi les meilleurs suivants (pool)
            top.extend(allr)
        return allr[0], True

    from resilience.attack.baselines import greedy_attack
    from resilience.evaluation.fast_ecmp import FastEcmpEvaluator
    fast = FastEcmpEvaluator()
    cands = {greedy_attack(topo, traffic, fm, fast).scenario}
    if policy is not None:
        from resilience.rl.search import gnn_search_attack
        cands.add(gnn_search_attack(policy, topo, traffic, fm, fast).scenario)
    best = max((ex.evaluate(topo, traffic, s) for s in cands), key=lambda r: (r.damage, r.mlu))
    return best, False


# ------------------------------------------------------------------ MILP du défenseur
@dataclass
class DefenseResult:
    plan: list[Reinforcement]
    reinforced: Topology
    worst_before: float
    worst_after: float               # pire dommage trouvé par l'attaquant après renforcement
    certified: bool                  # vrai si l'attaquant final était exhaustif
    iterations: int
    pool: list[frozenset] = field(default_factory=list)
    cost: float = 0.0
    seconds: float = 0.0
    history: list[dict] = field(default_factory=list)


def candidate_links(topo: Topology, max_hops: int = 3, max_new: int = 30) -> list[Edge]:
    """Nouveaux liens candidats : paires non reliées à au plus `max_hops` sauts (un lien
    géographiquement plausible), les plus éloignées d'abord (plus de redondance)."""
    g = nx.Graph(topo.edges)
    g.add_nodes_from(topo.nodes)
    existing = set(topo.edges)
    out = []
    for u, dists in nx.all_pairs_shortest_path_length(g, cutoff=max_hops):
        for v, d in dists.items():
            e = _norm(u, v)
            if u < v and d >= 2 and e not in existing:
                out.append((d, e))
    out.sort(key=lambda x: -x[0])
    return [e for _d, e in out[:max_new]]


def solve_defense_milp(topo: Topology, traffic: TrafficMatrix, pool: list[frozenset],
                       budget: float, delta: float, new_link_cap: float,
                       cost_capacity: float = 1.0, cost_new_link: float = 1.0,
                       max_modules: int = 3, new_links: list[Edge] | None = None,
                       time_limit: int = 30, gap: float = 0.01):
    """MILP : minimise la pire perte (fraction du trafic) sur les scénarios du pool.
    Variables : m_e ∈ {0..max_modules} modules de +delta sur le lien e ; y_l ∈ {0,1} nouveau
    lien l ; flots agrégés par SOURCE pour chaque scénario (formulation compacte exacte)."""
    new_links = candidate_links(topo) if new_links is None else new_links
    demands = {(s, t): d for (s, t), d in traffic.demands.items() if d > 0 and s != t}
    total = sum(demands.values()) or 1.0
    sources = sorted({s for s, _ in demands})
    links = list(topo.edges) + new_links

    prob = pulp.LpProblem("robust_defense", pulp.LpMinimize)
    add = (lambda n, lo=None, up=None, cat="Continuous":
           prob.add_variable(n, lowBound=lo, upBound=up, cat=cat)) if hasattr(prob, "add_variable") \
        else (lambda n, lo=None, up=None, cat="Continuous": pulp.LpVariable(n, lo, up, cat))

    m = {e: add(f"m_{e[0]}_{e[1]}", 0, max_modules, "Integer") for e in topo.edges}
    y = {e: add(f"y_{e[0]}_{e[1]}", 0, 1, "Integer") for e in new_links}
    z = add("z", 0, 1)

    cost = cost_capacity * pulp.lpSum(m.values()) + cost_new_link * pulp.lpSum(y.values())
    prob += cost <= budget

    lost_terms = []
    for p, failed in enumerate(pool):
        alive = [e for e in links if e not in failed]
        adj: dict[int, list[int]] = {n: [] for n in topo.nodes}
        for u, v in alive:
            adj[u].append(v); adj[v].append(u)
        f = {}
        for s in sources:
            for u, v in alive:
                f[(s, u, v)] = add(f"f_{p}_{s}_{u}_{v}", 0)
                f[(s, v, u)] = add(f"f_{p}_{s}_{v}_{u}", 0)
        served = {(s, t): add(f"x_{p}_{s}_{t}", 0, d) for (s, t), d in demands.items()}
        for s in sources:
            for n in topo.nodes:
                out = pulp.lpSum(f[(s, n, w)] for w in adj[n])
                inn = pulp.lpSum(f[(s, w, n)] for w in adj[n])
                if n == s:
                    rhs = pulp.lpSum(served[(s, t)] for (ss, t) in demands if ss == s)
                else:
                    rhs = -served[(s, n)] if (s, n) in demands else 0
                prob += out - inn == rhs
        for e in alive:
            u, v = e
            load = pulp.lpSum(f[(s, u, v)] + f[(s, v, u)] for s in sources)
            if e in m:
                prob += load <= topo.capacity[e] + delta * m[e]
            else:
                prob += load <= new_link_cap * y[e]
        lost = (total - pulp.lpSum(served.values())) / total
        prob += z >= lost
        lost_terms.append(lost)

    # objectif : pire cas d'abord, puis perte moyenne, puis coût (départage)
    prob += z + 1e-2 * pulp.lpSum(lost_terms) / max(1, len(lost_terms)) + 1e-4 * cost
    prob.solve(lp_solver(timeLimit=time_limit, gapRel=gap))

    val = lambda v: float(v.value() or 0.0)
    plan = [Reinforcement("capacity", e, delta * round(val(m[e]))) for e in topo.edges
            if round(val(m[e])) > 0]
    plan += [Reinforcement("new_link", e, new_link_cap) for e in new_links if round(val(y[e])) > 0]
    plan_cost = sum(cost_capacity * round(r.amount / delta) if r.kind == "capacity"
                    else cost_new_link for r in plan)
    return plan, val(z), plan_cost


def apply_plan(topo: Topology, plan: list[Reinforcement]) -> Topology:
    for r in plan:
        topo = apply_reinforcement(topo, r)
    return topo


def robust_defense(topo: Topology, traffic: TrafficMatrix, fm: FailureModel, budget: float,
                   delta: float = 5.0, new_link_cap: float = 5.0, policy=None,
                   cost_capacity: float = 1.0, cost_new_link: float = 1.0,
                   max_iters: int = 12, exhaustive_limit: int = 600, tol: float = 1e-4,
                   add_per_iter: int = 3, log=None) -> DefenseResult:
    t0 = time.perf_counter()
    ex = ExactFlowEvaluator()
    first, _ = exact_attack(topo, traffic, fm, policy, exhaustive_limit, ex)
    pool = [_link_set(topo, first.scenario)]
    new_links = candidate_links(topo)
    plan, reinforced, predicted, found, certified = [], topo, 0.0, first, False
    history = []
    for it in range(1, max_iters + 1):
        plan, predicted, cost = solve_defense_milp(
            topo, traffic, pool, budget, delta, new_link_cap, cost_capacity,
            cost_new_link, new_links=new_links)
        reinforced = apply_plan(topo, plan)
        top: list = []
        found, certified = exact_attack(reinforced, traffic, fm, policy, exhaustive_limit, ex, top)
        history.append({"iteration": it, "pool": len(pool), "milp_worst": predicted,
                        "attack_worst": found.damage})
        if log:
            log(f"  itération {it} : pool={len(pool)} · MILP prévoit {predicted:.3f} · "
                f"attaquant trouve {found.damage:.3f}")
        new = _link_set(reinforced, found.scenario)
        if found.damage <= predicted + tol or new in pool:
            break
        pool.append(new)
        # on ajoute aussi les scénarios suivants qui battent la prévision : moins d'itérations
        for r in top[1:]:
            if len(pool) >= len(history) * add_per_iter + 1 or r.damage <= predicted + tol:
                break
            s2 = _link_set(reinforced, r.scenario)
            if s2 not in pool:
                pool.append(s2)
    return DefenseResult(plan=plan, reinforced=reinforced, worst_before=first.damage,
                         worst_after=found.damage, certified=certified, iterations=len(history),
                         pool=pool, cost=sum(cost_capacity * round(r.amount / delta)
                                             if r.kind == "capacity" else cost_new_link
                                             for r in plan),
                         seconds=time.perf_counter() - t0, history=history)
