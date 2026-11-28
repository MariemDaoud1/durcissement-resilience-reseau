from __future__ import annotations
from dataclasses import dataclass
from resilience.contracts import Topology, TrafficMatrix, FailureModel, DamageResult
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator
from resilience.hybrid.attacker import hybrid_attack, AttackReport


@dataclass
class ResilienceReport:
    topo_name: str
    k: int
    worst: DamageResult                # pire scénario
    verified: DamageResult | None     
    source: str                        
    threshold: float
    attack: AttackReport

    @property
    def damage(self) -> float:
        # on juge sur l'exact si disponible, sinon sur le rapide
        return (self.verified or self.worst).damage

    @property
    def resilient(self) -> bool:
        return self.damage <= self.threshold

    def summary(self) -> str:
        verdict = "RÉSILIENT" if self.resilient else "VULNÉRABLE"
        els = sorted((self.verified or self.worst).scenario.failed)
        return (f"[{self.topo_name}] critère N-{self.k} : {verdict}\n"
                f"  pire dommage = {self.damage:.3f} (seuil {self.threshold})\n"
                f"  pire scénario = {els}  (trouvé par : {self.source})")


class HybridAgent:
    # Agent hybride : combine plusieurs stratégies d'attaque pour évaluer la résilience

    def __init__(self, model=None, fast_evaluator=None, exact_evaluator=None):
        self.model = model
        self.fast = fast_evaluator or FastEcmpEvaluator()
        self.exact = exact_evaluator

    def assess(self, topo: Topology, traffic: TrafficMatrix,
               fm: FailureModel, threshold: float = 0.0) -> ResilienceReport:
        attack = hybrid_attack(topo, traffic, fm, self.fast,
                               model=self.model, exact_evaluator=self.exact)
        return ResilienceReport(
            topo_name=topo.name, k=fm.k,
            worst=attack.best, verified=attack.verified,
            source=attack.source, threshold=threshold, attack=attack,
        )