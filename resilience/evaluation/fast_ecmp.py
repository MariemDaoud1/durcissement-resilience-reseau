from __future__ import annotations
from collections import defaultdict
from dataclasses import dataclass, field
import networkx as nx
from resilience.contracts import Topology, TrafficMatrix, Scenario, DamageResult
from resilience.evaluation.base import residual_graph

MAX_PATHS = 128          # au-delà, répartition approchée (goulot au niveau de la demande)


@dataclass
class Routing:
    """Routage ECMP d'un scénario : charge offerte par lien et chemins de chaque demande."""
    load: dict[int, float] = field(default_factory=lambda: defaultdict(float))
    flows: list[tuple[float, list[list[int]]]] = field(default_factory=list)  # (d, chemins)
    total: float = 0.0
    disconnected: float = 0.0          # trafic sans chemin
    disconnected_pairs: int = 0
    graph: nx.Graph | None = None


def _paths(pred: dict, g: nx.Graph, s: int, t: int, cap: int) -> list[list[int]] | None:
    # énumère les plus courts chemins s->t (indices de liens) à partir des prédécesseurs Dijkstra
    out: list[list[int]] = []
    stack = [(t, [])]
    while stack:
        n, acc = stack.pop()
        if n == s:
            out.append(acc[::-1])
            if len(out) > cap:
                return None
            continue
        for p in pred[n]:
            stack.append((p, acc + [g.edges[p, n]["idx"]]))
    return out


def ecmp_route(topo: Topology, traffic: TrafficMatrix, scenario: Scenario) -> Routing:
    # un seul Dijkstra par SOURCE (et non par demande)
    g = residual_graph(topo, scenario)
    r = Routing(graph=g)
    by_src: dict[int, list[tuple[int, float]]] = defaultdict(list)
    for (s, t), d in traffic.demands.items():
        if d <= 0 or s == t:
            continue
        r.total += d
        by_src[s].append((t, d))

    for s, items in by_src.items():
        if s not in g:
            for _t, d in items:
                r.disconnected += d; r.disconnected_pairs += 1
            continue
        pred, dist = nx.dijkstra_predecessor_and_distance(g, s, weight="weight")
        for t, d in items:
            if t not in dist:
                r.disconnected += d; r.disconnected_pairs += 1
                continue
            paths = _paths(pred, g, s, t, MAX_PATHS)
            if paths is None:
                # trop de chemins égaux : charge exacte par comptage, et la demande entière
                # est limitée par le pire lien qu'elle traverse (pessimiste, reste un majorant)
                fractions = _ecmp_fractions(pred, dist, g, s, t)
                for i, f in fractions.items():
                    r.load[i] += d * f
                r.flows.append((d, [list(fractions)]))
                continue
            share = d / len(paths)                  # ECMP : parts égales par chemin
            for p in paths:
                for i in p:
                    r.load[i] += share
            r.flows.append((d, paths))
    return r


def _ecmp_fractions(pred, dist, g, s, t) -> dict[int, float]:
    # fraction des plus courts chemins s->t passant par chaque lien : σ(s,u)·σ(v,t)/σ(s,t)
    nodes = set()
    stack = [t]
    while stack:
        n = stack.pop()
        if n in nodes:
            continue
        nodes.add(n); stack.extend(pred[n])
    order = sorted(nodes, key=dist.__getitem__)
    sig_s = {s: 1.0}
    for n in order:
        if n != s:
            sig_s[n] = sum(sig_s[p] for p in pred[n])
    sig_t = {t: 1.0}
    for n in reversed(order):
        for p in pred[n]:
            sig_t[p] = sig_t.get(p, 0.0) + sig_t[n]
    tot = sig_s[t]
    return {g.edges[p, n]["idx"]: sig_s[p] * sig_t[n] / tot for n in nodes for p in pred[n]}


def congestion_loss(r: Routing, capacity: dict[int, float]) -> float:
    # chaque chemin est limité par son lien le plus saturé : il n'en passe que min(1, c/charge).
    # Le trafic délivré respecte toutes les capacités -> perte >= perte du routage optimal (exact).
    ratio = {i: (min(1.0, capacity[i] / l) if l > 0 and capacity[i] > 0 else (1.0 if l <= 0 else 0.0))
             for i, l in r.load.items()}
    lost = 0.0
    for d, paths in r.flows:
        share = d / len(paths)
        for p in paths:
            lost += share * (1.0 - min((ratio[i] for i in p), default=1.0))
    return lost


class FastEcmpEvaluator:
    """Routage plus courts chemins + ECMP. Fournit un MAJORANT du dommage.

    dommage = (trafic déconnecté + trafic perdu par saturation) / trafic total.
    Avec `congestion=False`, seul le trafic déconnecté compte (ancien comportement).
    """

    def __init__(self, congestion: bool = True):
        self.congestion = congestion

    def evaluate(self, topo: Topology, traffic: TrafficMatrix,
                 scenario: Scenario) -> DamageResult:
        r = ecmp_route(topo, traffic, scenario)
        g = r.graph
        capacity = {data["idx"]: data["capacity"] for _u, _v, data in g.edges(data=True)}

        mlu = 0.0
        for i, c in capacity.items():
            if c > 0:
                mlu = max(mlu, r.load.get(i, 0.0) / c)

        congested = congestion_loss(r, capacity) if self.congestion else 0.0
        total = r.total
        damage = (r.disconnected + congested) / total if total else 0.0
        damage = min(1.0, damage)
        feasible = (r.disconnected == 0.0) and (mlu <= 1.0 + 1e-9)
        return DamageResult(
            scenario, damage, mlu, "fast",
            feasible=feasible,
            meta={"disconnected_pairs": float(r.disconnected_pairs),
                  "disconnected_damage": r.disconnected / total if total else 0.0,
                  "congestion_damage": congested / total if total else 0.0},
        )
