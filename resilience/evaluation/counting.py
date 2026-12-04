from __future__ import annotations
from resilience.contracts import Topology, TrafficMatrix, Scenario, DamageResult


class CountingEvaluator:
    """Enveloppe un évaluateur : compte les appels RÉELS et mémorise les scénarios déjà vus
    (un même ensemble de pannes n'est jamais recalculé). Sert aussi au benchmark (coût)."""

    def __init__(self, inner, cache: bool = True):
        self.inner, self.cache = inner, cache
        self.calls = 0
        self._memo: dict = {}
        self._key = None

    def evaluate(self, topo: Topology, traffic: TrafficMatrix,
                 scenario: Scenario) -> DamageResult:
        net = (id(topo), id(traffic))
        if net != self._key:                    # autre réseau : on vide le cache
            self._key, self._memo, self._refs = net, {}, (topo, traffic)
        if self.cache and scenario.failed in self._memo:
            return self._memo[scenario.failed]
        self.calls += 1
        r = self.inner.evaluate(topo, traffic, scenario)
        if self.cache:
            self._memo[scenario.failed] = r
        return r
