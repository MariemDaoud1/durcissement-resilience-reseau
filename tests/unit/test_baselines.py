from resilience.contracts import FailureModel, Scenario
from resilience.data.topology import load_edgelist
from resilience.data.traffic import TrafficMatrix
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator
from resilience.attack.baselines import random_attack, greedy_attack, _severity


def _setup(k=1):
    topo = load_edgelist("data_assets/reseau.csv", 1, "MonReseau")
    traffic = TrafficMatrix({(0, 4): 3.0, (0, 3): 4.0, (2, 3): 2.0})
    fm = FailureModel(k=k, allowed_kinds=("link",), eval_budget=1000)
    return topo, traffic, fm, FastEcmpEvaluator()


def test_glouton_trouve_un_point_faible():
    topo, traffic, fm, ev = _setup(k=1)
    intact = ev.evaluate(topo, traffic, Scenario())
    pire = greedy_attack(topo, traffic, fm, ev)
    assert _severity(pire) > _severity(intact)      # il dégrade vraiment le réseau

def test_glouton_au_moins_aussi_bon_que_aleatoire():
    topo, traffic, fm, ev = _setup(k=1)
    g = greedy_attack(topo, traffic, fm, ev)
    r = random_attack(topo, traffic, fm, ev, n_trials=100, seed=0)
    # à k=1 le glouton teste TOUS les liens → il est optimal, donc >= aléatoire
    assert _severity(g) >= _severity(r)

def test_glouton_monotone_en_k():
    topo, traffic, fm2, ev = _setup(k=2)
    topo, traffic, fm1, ev = _setup(k=1)
    un = greedy_attack(topo, traffic, fm1, ev)
    deux = greedy_attack(topo, traffic, fm2, ev)
    assert _severity(deux) >= _severity(un)         # plus de pannes = pas moins grave