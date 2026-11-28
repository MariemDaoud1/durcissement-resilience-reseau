from resilience.contracts import FailureModel
from resilience.data.topology import load_edgelist
from resilience.data.traffic import TrafficMatrix
from resilience.evaluation.exact_flow import ExactFlowEvaluator
from resilience.hybrid.agent import HybridAgent


def _setup(k=2):
    topo = load_edgelist("data_assets/reseau.csv", 1, "MonReseau")
    tm = TrafficMatrix({(0, 4): 3.0, (0, 3): 4.0, (2, 3): 2.0})
    fm = FailureModel(k=k, allowed_kinds=("link",), eval_budget=10_000)
    return topo, tm, fm


def test_verdict_vulnerable_seuil_zero():
    topo, tm, fm = _setup(k=2)
    rep = HybridAgent(exact_evaluator=ExactFlowEvaluator()).assess(topo, tm, fm, threshold=0.0)
    assert rep.resilient is False         
    assert rep.damage == 1.0

def test_verdict_bascule_avec_le_seuil():
    topo, tm, fm = _setup(k=2)
    rep = HybridAgent(exact_evaluator=ExactFlowEvaluator()).assess(topo, tm, fm, threshold=1.0)
    assert rep.resilient is True          

def test_verdict_utilise_la_valeur_exacte():
    topo, tm, fm = _setup(k=2)
    rep = HybridAgent(exact_evaluator=ExactFlowEvaluator()).assess(topo, tm, fm)
    assert rep.verified is not None
    assert rep.damage == rep.verified.damage