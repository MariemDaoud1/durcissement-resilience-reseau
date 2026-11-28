from resilience.contracts import Scenario
from resilience.data.topology import load_edgelist
from resilience.data.traffic import TrafficMatrix
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator
from resilience.evaluation.exact_flow import ExactFlowEvaluator


def _setup():
    topo = load_edgelist("data_assets/reseau.csv", 1, "MonReseau")
    traffic = TrafficMatrix({(0, 4): 3.0, (0, 3): 4.0, (2, 3): 2.0})
    return topo, traffic, FastEcmpEvaluator(), ExactFlowEvaluator()


def test_exact_intact_zero():
    topo, traffic, _, ex = _setup()
    r = ex.evaluate(topo, traffic, Scenario())
    assert r.damage == 0.0 and r.feasible is True
    assert r.mlu <= 1.0 + 1e-6

def test_exact_minore_fast():                 # exact >= fast, toujours
    topo, traffic, fa, ex = _setup()
    sc = Scenario(frozenset({"l:4"}))
    assert ex.evaluate(topo, traffic, sc).damage >= fa.evaluate(topo, traffic, sc).damage

def test_exact_voit_la_surcharge():           # ce que fast rate, exact le chiffre
    topo, traffic, fa, ex = _setup()
    sc = Scenario(frozenset({"l:4"}))
    assert fa.evaluate(topo, traffic, sc).damage == 0.0     # fast : rien de coupé
    assert ex.evaluate(topo, traffic, sc).damage > 0.0      # exact : pertes réelles