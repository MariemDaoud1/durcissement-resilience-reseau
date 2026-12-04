from __future__ import annotations
import pulp
from resilience.contracts import Topology, TrafficMatrix, Scenario, DamageResult
from resilience.evaluation.base import residual_graph


def _var(prob, name, low=None, up=None):
    # PuLP >= 4 : les variables appartiennent au problème ; PuLP 2.x : LpVariable
    if hasattr(prob, "add_variable"):
        return prob.add_variable(name, lowBound=low, upBound=up)
    return pulp.LpVariable(name, lowBound=low, upBound=up)


def lp_solver(**options):
    # PuLP 2/3 : CBC embarqué ; PuLP 4 : CBC n'est plus fourni -> HiGHS (pip install pulp[highs])
    # options : timeLimit, gapRel (acceptées par CBC et HiGHS)
    if hasattr(pulp, "PULP_CBC_CMD"):
        return pulp.PULP_CBC_CMD(msg=False, **options)
    for name in ("HiGHS", "COIN_CMD", "HiGHS_CMD", "GLPK_CMD"):
        try:
            solver = pulp.getSolver(name, msg=False, **options)
            if solver.available():
                return solver
        except Exception:
            continue
    raise RuntimeError("Aucun solveur LP disponible : pip install \"pulp[highs]\"")


class ExactFlowEvaluator:
    #Routage exact (programmation linéaire). Fournit un MINORANT du dommage

    def evaluate(self, topo: Topology, traffic: TrafficMatrix,
                 scenario: Scenario) -> DamageResult:
        g = residual_graph(topo, scenario)
        demands = [(s, t, d) for (s, t), d in traffic.demands.items() if d > 0]
        total = sum(d for _, _, d in demands)

        # demande dont une extrémité a disparu (nœud en panne) : perdue d'office
        live = [(s, t, d) for (s, t, d) in demands if s in g and t in g]
        dead = sum(d for (s, t, d) in demands if not (s in g and t in g))

        prob = pulp.LpProblem("min_unrouted", pulp.LpMinimize)

        cap = {(u, v): data["capacity"] for u, v, data in g.edges(data=True)}

        f, unrouted = {}, {}
        for k, (s, t, d) in enumerate(live):
            unrouted[k] = _var(prob, f"u_{k}", 0, d)
            for (u, v) in cap:                       # 2 sens par arête
                f[(k, u, v)] = _var(prob, f"f_{k}_{u}_{v}", 0)
                f[(k, v, u)] = _var(prob, f"f_{k}_{v}_{u}", 0)

        # objectif : minimiser le trafic non routé
        prob += pulp.lpSum(unrouted.values())

        # conservation du flot (demande servie = d - non routé)
        for k, (s, t, d) in enumerate(live):
            served = d - unrouted[k]
            for n in g.nodes():
                out = pulp.lpSum(f[(k, n, w)] for w in g.neighbors(n))
                inn = pulp.lpSum(f[(k, w, n)] for w in g.neighbors(n))
                rhs = served if n == s else (-served if n == t else 0)
                prob += out - inn == rhs

        # capacité partagée par les 2 sens de chaque arête
        for (u, v), c in cap.items():
            prob += pulp.lpSum(
                f[(k, u, v)] + f[(k, v, u)] for k in range(len(live))
            ) <= c

        out = prob.solve(lp_solver())
        status = getattr(out, "status", out)      # PuLP 4 : LpSolveStats ; PuLP 2 : int
        status = int(getattr(status, "value", status))

        lp_unrouted = sum((unrouted[k].value() or 0.0) for k in range(len(live)))
        total_unrouted = dead + lp_unrouted
        damage = total_unrouted / total if total else 0.0

        mlu = 0.0
        for (u, v), c in cap.items():
            load = sum((f[(k, u, v)].value() or 0.0) + (f[(k, v, u)].value() or 0.0)
                       for k in range(len(live)))
            mlu = max(mlu, load / c)

        feasible = (damage == 0.0)        # exact : MLU<=1 par construction
        return DamageResult(scenario, damage, mlu, "exact",
                            feasible=feasible,
                            meta={"status": float(status)})