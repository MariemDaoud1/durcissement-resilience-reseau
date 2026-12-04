import math
from resilience.contracts import FailureModel
from resilience.data.generate import topology_library
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator
from resilience.rl.policy import GNNPolicy
from resilience.rl.train_gnn import train, rollout_episode


def test_entrainement_tourne_et_loss_finie():
    lib = topology_library(4, sizes=(6, 7), seed=0)
    fm = FailureModel(k=2, allowed_kinds=("link",), eval_budget=1000)
    pol, hist = train(GNNPolicy(), lib, fm, FastEcmpEvaluator(),
                      iters=3, episodes_per_iter=4, seed=0)
    assert len(hist) == 3
    assert all(math.isfinite(l) for l in hist)            

def test_episode_respecte_le_budget_k():
    lib = topology_library(2, sizes=(6,), seed=1)
    fm = FailureModel(k=2, allowed_kinds=("link",), eval_budget=1000)
    topo, tr = lib[0]
    trans = rollout_episode(GNNPolicy(), topo, tr, fm, FastEcmpEvaluator())
    assert 1 <= len(trans) <= fm.k                       