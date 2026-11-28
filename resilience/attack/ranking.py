from __future__ import annotations
import itertools, random
from math import comb
from resilience.contracts import Topology, TrafficMatrix, FailureModel, Scenario, DamageResult
from resilience.failure.scenario import elements
from resilience.attack.baselines import _severity


def worst_scenarios(topo: Topology, traffic: TrafficMatrix, fm: FailureModel,
                    evaluator, n_top: int = 5, seed: int = 0) -> list[DamageResult]:
    # Renvoie les n_top pires scénarios de taille k, selon l'évaluateur donné.
    pool = elements(topo, fm)
    if fm.k > len(pool):
        return []

    if comb(len(pool), fm.k) <= fm.eval_budget:
        combos = itertools.combinations(pool, fm.k)          # exact
    else:
        rng = random.Random(seed)
        combos = (tuple(rng.sample(pool, fm.k)) for _ in range(fm.eval_budget))  # approché

    seen: set[frozenset] = set()
    results: list[DamageResult] = []
    for c in combos:
        key = frozenset(c)
        if key in seen:
            continue
        seen.add(key)
        results.append(evaluator.evaluate(topo, traffic, Scenario(key)))

    results.sort(key=_severity, reverse=True)                # du pire au moins pire
    return results[:n_top]