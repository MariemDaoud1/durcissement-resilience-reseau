from resilience.contracts import FailureModel
from resilience.data.generate import topology_library
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator
from resilience.rl.policy import GNNPolicy
from resilience.rl.train_gnn import train
from resilience.rl.generalize import gnn_attack, compare


def test_gnn_attaque_sur_reseau_inconnu():
    libA = topology_library(4, sizes=(6, 7), seed=0)
    libB = topology_library(3, sizes=(6, 7), seed=999)    
    fm = FailureModel(k=2, allowed_kinds=("link",), eval_budget=1000)
    ev = FastEcmpEvaluator()
    pol, _ = train(GNNPolicy(), libA, fm, ev, iters=3, episodes_per_iter=4, seed=0)

    r = gnn_attack(pol, *libB[0], fm, ev)                 
    assert 0.0 <= r.damage <= 1.0

    rows = compare(pol, libB, fm, ev)
    assert len(rows) == len(libB)
    assert all("gnn" in row and "glouton" in row for row in rows)