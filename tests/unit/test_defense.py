from resilience.contracts import FailureModel
from resilience.data.topology import load_edgelist
from resilience.data.traffic import TrafficMatrix
from resilience.evaluation.exact_flow import ExactFlowEvaluator
from resilience.defense.reinforce import greedy_defense, worst_damage


def _setup(k):
    topo = load_edgelist("data_assets/reseau.csv", 1, "MonReseau")
    tm = TrafficMatrix({(0, 4): 3.0, (0, 3): 4.0, (2, 3): 2.0})
    fm = FailureModel(k=k, allowed_kinds=("link",), eval_budget=10_000)
    return topo, tm, fm, ExactFlowEvaluator()


def test_renforcement_reduit_le_pire_dommage():
    topo, tm, fm, ev = _setup(k=1)
    before = worst_damage(topo, tm, fm, ev)
    plan, _, after = greedy_defense(topo, tm, fm, ev, budget=2)
    assert after <= before
    assert len(plan) >= 1

def test_defense_contre_isolation_ajoute_un_lien():
    topo, tm, fm, ev = _setup(k=2)              
    plan, _, after = greedy_defense(topo, tm, fm, ev, budget=3)
    assert after < 1.0                          
    assert any(r.kind == "new_link" for r in plan)   