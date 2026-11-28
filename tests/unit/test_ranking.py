from resilience.contracts import FailureModel
from resilience.data.topology import load_edgelist
from resilience.data.traffic import TrafficMatrix
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator
from resilience.attack.baselines import greedy_attack, _severity
from resilience.attack.ranking import worst_scenarios


def _setup(k=2):
    topo = load_edgelist("data_assets/reseau.csv", 1, "MonReseau")
    tm = TrafficMatrix({(0, 4): 3.0, (0, 3): 4.0, (2, 3): 2.0})
    fm = FailureModel(k=k, allowed_kinds=("link",), eval_budget=10_000)
    return topo, tm, fm, FastEcmpEvaluator()


def test_classement_decroissant_et_distinct():
    topo, tm, fm, ev = _setup()
    res = worst_scenarios(topo, tm, fm, ev, n_top=5)
    sev = [_severity(r) for r in res]
    assert sev == sorted(sev, reverse=True)               
    assert len({r.scenario.failed for r in res}) == len(res)  

def test_pire_exhaustif_au_moins_glouton():
    topo, tm, fm, ev = _setup()
    top = worst_scenarios(topo, tm, fm, ev, n_top=1)[0]
    gl = greedy_attack(topo, tm, fm, ev)
    assert _severity(top) >= _severity(gl)                 
    assert top.damage == 1.0                                