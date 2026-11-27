from resilience.contracts import Scenario
from resilience.data.topology import load_edgelist
from resilience.data.traffic import TrafficMatrix
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator


def _setup():
    topo = load_edgelist("data_assets/reseau.csv", 1, "MonReseau")
    traffic = TrafficMatrix({(0, 4): 3.0, (0, 3): 4.0, (2, 3): 3.0})
    return topo, traffic, FastEcmpEvaluator()


def test_aucune_panne_dommage_nul():
    topo, traffic, ev = _setup()
    r = ev.evaluate(topo, traffic, Scenario())
    assert r.damage == 0.0

def test_couper_un_lien_augmente_le_dommage():
    topo, traffic, ev = _setup()
    sans = ev.evaluate(topo, traffic, Scenario())
    avec = ev.evaluate(topo, traffic, Scenario(frozenset({"l:4"})))  # coupe (2,4)
    assert sans.feasible is True          # réseau intact : OK
    assert avec.mlu > sans.mlu            # couper un lien charge davantage les autres
    assert avec.feasible is False         # ici MLU=2.8 → surcharge → non faisable