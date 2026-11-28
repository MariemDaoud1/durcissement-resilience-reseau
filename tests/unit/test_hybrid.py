from resilience.contracts import FailureModel
from resilience.data.topology import load_edgelist
from resilience.data.traffic import TrafficMatrix
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator
from resilience.evaluation.exact_flow import ExactFlowEvaluator
from resilience.attack.baselines import greedy_attack, _severity
from resilience.hybrid.attacker import hybrid_attack


def _setup(k=2):
    topo = load_edgelist("data_assets/reseau.csv", 1, "R")
    tm = TrafficMatrix({(0, 4): 3.0, (0, 3): 4.0, (2, 3): 2.0})
    fm = FailureModel(k=k, allowed_kinds=("link",), eval_budget=10_000)
    return topo, tm, fm, FastEcmpEvaluator()


def test_hybride_jamais_pire_que_glouton():       
    topo, tm, fm, ev = _setup()
    rep = hybrid_attack(topo, tm, fm, ev)         
    gl = greedy_attack(topo, tm, fm, ev)
    assert _severity(rep.best) >= _severity(gl)
    assert rep.source in rep.candidates

def test_hybride_validation_exacte():             
    topo, tm, fm, ev = _setup()
    rep = hybrid_attack(topo, tm, fm, ev, exact_evaluator=ExactFlowEvaluator())
    assert rep.verified is not None
    assert rep.verified.mode == "exact"
    assert rep.verified.scenario == rep.best.scenario