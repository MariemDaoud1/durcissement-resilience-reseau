from __future__ import annotations
import random
from typing import Protocol
from resilience.contracts import (
    Topology, TrafficMatrix, FailureModel, Scenario, DamageResult,
)
from resilience.failure.scenario import elements


class Evaluator(Protocol):
    def evaluate(self, topo: Topology, traffic: TrafficMatrix,
                 scenario: Scenario) -> DamageResult: ...


def _severity(r: DamageResult) -> tuple[float, float]:
    # Gravité d'un scénario 
    return (r.damage, r.mlu)


def random_attack(topo: Topology, traffic: TrafficMatrix, fm: FailureModel,
                  evaluator: Evaluator, n_trials: int = 100,
                  seed: int = 0) -> DamageResult:
    # Tire des scénarios de taille k au hasard, renvoie le PIRE trouvé.
    rng = random.Random(seed)
    pool = elements(topo, fm)
    budget = min(n_trials, fm.eval_budget)
    best: DamageResult | None = None
    for _ in range(budget):
        failed = frozenset(rng.sample(pool, min(fm.k, len(pool))))
        res = evaluator.evaluate(topo, traffic, Scenario(failed))
        if best is None or _severity(res) > _severity(best):
            best = res
    return best if best is not None else evaluator.evaluate(
        topo, traffic, Scenario())


def greedy_attack(topo: Topology, traffic: TrafficMatrix, fm: FailureModel,
                  evaluator: Evaluator) -> DamageResult:
    # Attaque gloutonne : à chaque pas, ajoute l'élément qui aggrave le plus
    pool = elements(topo, fm)
    chosen: set[str] = set()
    best_res = evaluator.evaluate(topo, traffic, Scenario())   # état intact
    calls = 0
    for _ in range(fm.k):
        best_elem, best_local = None, None
        for e in pool:
            if e in chosen or calls >= fm.eval_budget:
                continue
            res = evaluator.evaluate(topo, traffic, Scenario(frozenset(chosen | {e})))
            calls += 1
            if best_local is None or _severity(res) > _severity(best_local):
                best_local, best_elem = res, e
        if best_elem is None:
            break
        chosen.add(best_elem)
        best_res = best_local
    return best_res