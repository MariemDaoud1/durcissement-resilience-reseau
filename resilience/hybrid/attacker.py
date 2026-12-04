from __future__ import annotations
from dataclasses import dataclass, field
from resilience.contracts import (
    Topology, TrafficMatrix, FailureModel, DamageResult,
)
from resilience.failure.scenario import valid
from resilience.attack.baselines import random_attack, greedy_attack, _severity


@dataclass
class AttackReport:
    best: DamageResult                        # pire scénario retenu
    source: str                               # qui l'a trouvé : greedy / rl / random
    candidates: dict[str, DamageResult] = field(default_factory=dict)
    verified: DamageResult | None = None       


def hybrid_attack(topo: Topology, traffic: TrafficMatrix, fm: FailureModel,
                  fast_evaluator, model=None, exact_evaluator=None,
                  n_random: int = 100) -> AttackReport:
    # Attaque hybride : on combine plusieurs stratégies (glouton, RL, aléatoire)
    cands: dict[str, DamageResult] = {}
    cands["random"] = random_attack(topo, traffic, fm, fast_evaluator, n_trials=n_random)
    cands["greedy"] = greedy_attack(topo, traffic, fm, fast_evaluator)
    if model is not None:
        from resilience.rl.attacker import rl_attack
        cands["rl"] = rl_attack(model, topo, traffic, fm, fast_evaluator)

    # GARDE-FOU : ne garder que les scénarios valides (budget k respecté)
    cands = {name: r for name, r in cands.items() if valid(r.scenario, fm)}

    # SÉLECTION : on retient le PIRE (max de gravité)
    source = max(cands, key=lambda n: _severity(cands[n]))
    best = cands[source]

    # VALIDATION : re-mesurer le scénario retenu avec l'évaluateur exact
    verified = None
    if exact_evaluator is not None:
        verified = exact_evaluator.evaluate(topo, traffic, best.scenario)

    return AttackReport(best=best, source=source, candidates=cands, verified=verified)
