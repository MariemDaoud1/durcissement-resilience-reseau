from __future__ import annotations
from dataclasses import dataclass, replace
import itertools
from typing import Callable, Literal
from resilience.contracts import Topology, TrafficMatrix, FailureModel, Edge
from resilience.attack.ranking import worst_scenarios


@dataclass(frozen=True)
class Reinforcement:
    kind: Literal["capacity", "new_link"]
    edge: Edge
    amount: float

    def describe(self) -> str:
        if self.kind == "capacity":
            return f"+{self.amount:g} de capacité sur le lien {self.edge}"
        return f"nouveau lien {self.edge} (capacité {self.amount:g})"


def _norm(u: int, v: int) -> Edge:
    return (min(u, v), max(u, v))


def apply_reinforcement(topo: Topology, r: Reinforcement) -> Topology:
    # Applique un renforcement à la topologie, renvoie une nouvelle topologie.
    cap, w, edges = dict(topo.capacity), dict(topo.weight), list(topo.edges)
    e = _norm(*r.edge)
    if r.kind == "capacity":
        cap[e] = cap[e] + r.amount
    elif e not in cap:                       # new_link
        edges.append(e)
        cap[e], w[e] = r.amount, 1.0
    return replace(topo, edges=tuple(edges), capacity=cap, weight=w)


def worst_damage(topo, traffic, fm, evaluator, attacker: Callable | None = None) -> float:
    # Renvoie le pire dommage possible pour la topologie donnée, selon l'évaluateur.
    if attacker is not None:
        return attacker(topo, traffic, fm, evaluator).damage
    top = worst_scenarios(topo, traffic, fm, evaluator, n_top=1)
    return top[0].damage if top else 0.0


def _candidates(topo: Topology, delta: float, new_link_cap: float) -> list[Reinforcement]:
    moves = [Reinforcement("capacity", e, delta) for e in topo.edges]          # + capacité
    existing = set(topo.edges)
    for u, v in itertools.combinations(topo.nodes, 2):                          # + redondance
        if _norm(u, v) not in existing:
            moves.append(Reinforcement("new_link", (u, v), new_link_cap))
    return moves


def greedy_defense(topo: Topology, traffic: TrafficMatrix, fm: FailureModel,
                   evaluator, budget: int, delta: float = 5.0,
                   new_link_cap: float = 5.0,
                   attacker: Callable | None = None):
    # Défense gloutonne : à chaque pas, applique le renforcement qui réduit le plus le pire dommage.
    plan: list[Reinforcement] = []
    current = topo
    dmg = worst_damage(current, traffic, fm, evaluator, attacker)
    for _ in range(budget):
        if dmg == 0.0:
            break
        best, best_dmg, best_topo = None, dmg, current
        for r in _candidates(current, delta, new_link_cap):
            cand = apply_reinforcement(current, r)
            d = worst_damage(cand, traffic, fm, evaluator, attacker)
            if d < best_dmg:                 # on garde le renforcement le plus efficace
                best, best_dmg, best_topo = r, d, cand
        if best is None:                     # plus rien n'améliore
            break
        plan.append(best)
        current, dmg = best_topo, best_dmg
    return plan, current, dmg
