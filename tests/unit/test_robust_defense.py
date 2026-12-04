"""Défenseur robuste (double oracle + MILP)."""
from resilience.contracts import Topology, TrafficMatrix, FailureModel, Scenario
from resilience.defense.robust import (apply_plan, candidate_links, exact_attack,
                                       robust_defense, solve_defense_milp)


def _chemin():
    # 0-1-2-3 en ligne + 0-2 : le lien (2,3) est un pont, toute demande vers 3 en dépend
    edges = ((0, 1), (0, 2), (1, 2), (2, 3))
    return Topology(1, "chemin", (0, 1, 2, 3), edges,
                    {e: 10.0 for e in edges}, {e: 1.0 for e in edges})


def test_candidats_hors_liens_existants():
    t = _chemin()
    c = candidate_links(t)
    assert c and all(e not in t.edges and e[0] < e[1] for e in c)


def test_milp_protege_le_pont():
    t = _chemin()
    tm = TrafficMatrix({(0, 3): 4.0})
    pool = [frozenset({(2, 3)})]                         # scénario : le pont tombe
    plan, z, cost = solve_defense_milp(t, tm, pool, budget=1, delta=5, new_link_cap=5)
    assert z < 1e-6 and cost <= 1
    assert any(r.kind == "new_link" and 3 in r.edge for r in plan)


def test_boucle_certifiee_et_jamais_pire():
    t = _chemin()
    tm = TrafficMatrix({(0, 3): 4.0, (1, 3): 3.0})
    fm = FailureModel(k=1, allowed_kinds=("link",), eval_budget=10_000)
    res = robust_defense(t, tm, fm, budget=2)
    assert res.certified
    assert res.worst_after <= res.worst_before
    assert res.worst_after < 1e-6                         # N-1 réparé avec 2 renforcements
    worst, cert = exact_attack(apply_plan(t, res.plan), tm, fm)
    assert cert and abs(worst.damage - res.worst_after) < 1e-9
