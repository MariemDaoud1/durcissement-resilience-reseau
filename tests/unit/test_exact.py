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

def test_encadrement_fast_exact():
    # déconnexion seule  <=  exact (routage optimal)  <=  fast ECMP avec saturation
    topo, traffic, fa, ex = _setup()
    sc = Scenario(frozenset({"l:4"}))
    deconnexion = FastEcmpEvaluator(congestion=False).evaluate(topo, traffic, sc).damage
    exact = ex.evaluate(topo, traffic, sc).damage
    rapide = fa.evaluate(topo, traffic, sc).damage
    assert deconnexion <= exact + 1e-9 <= rapide + 2e-9


def test_fast_voit_la_surcharge():
    # avant : fast ne comptait que les coupures et renvoyait 0 ici ; il compte désormais
    # le trafic perdu par saturation, comme l'exact
    topo, traffic, fa, ex = _setup()
    sc = Scenario(frozenset({"l:4"}))
    assert FastEcmpEvaluator(congestion=False).evaluate(topo, traffic, sc).damage == 0.0
    assert ex.evaluate(topo, traffic, sc).damage > 0.0
    r = fa.evaluate(topo, traffic, sc)
    assert r.damage > 0.0 and r.meta["congestion_damage"] > 0.0
