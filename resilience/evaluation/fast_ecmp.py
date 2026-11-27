from collections import defaultdict
import networkx as nx
from resilience.contracts import Topology, TrafficMatrix, Scenario, DamageResult
from resilience.evaluation.base import residual_graph


class FastEcmpEvaluator:
    #Routage plus courts chemins + ECMP. Fournit un MAJORANT du dommage

    def evaluate(self, topo: Topology, traffic: TrafficMatrix,
                 scenario: Scenario) -> DamageResult:
        g = residual_graph(topo, scenario)
        load: dict[int, float] = defaultdict(float)
        total = unrouted = 0.0
        disconnected = 0

        for (s, t), d in traffic.demands.items():
            total += d
            if s not in g or t not in g or not nx.has_path(g, s, t):
                unrouted += d
                disconnected += 1
                continue
            paths = list(nx.all_shortest_paths(g, s, t, weight="weight"))
            share = d / len(paths)                      # ECMP : répartition à parts égales
            for p in paths:
                for u, v in zip(p, p[1:]):
                    load[g.edges[u, v]["idx"]] += share

        mlu = 0.0
        for u, v in g.edges:
            cap = g.edges[u, v]["capacity"]
            if cap > 0:
                mlu = max(mlu, load[g.edges[u, v]["idx"]] / cap)

        damage = unrouted / total if total else 0.0
        feasible = (damage == 0.0) and (mlu <= 1.0)
        return DamageResult(
            scenario, damage, mlu, "fast",
            feasible=feasible,
            meta={"disconnected_pairs": float(disconnected)},
        )