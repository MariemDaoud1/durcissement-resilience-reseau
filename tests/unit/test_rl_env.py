from resilience.contracts import FailureModel
from resilience.data.topology import load_edgelist
from resilience.data.traffic import TrafficMatrix
from resilience.RL.env import AttackEnv


def _env(k=2):
    topo = load_edgelist("data_assets/reseau.csv", 1, "R")
    tm = TrafficMatrix({(0, 4): 3.0, (0, 3): 4.0, (2, 3): 2.0})
    return AttackEnv(topo, tm, FailureModel(k=k, allowed_kinds=("link",), eval_budget=1000))


def test_obs_et_masque_initial():
    env = _env()
    obs, _ = env.reset()
    assert obs.shape == (env.n,)
    assert env.action_masks().sum() == env.n          # rien de masqué au départ

def test_episode_termine_apres_k_et_masque_les_pannes():
    env = _env(k=2)
    env.reset()
    _, r1, term1, _, _ = env.step(0)
    assert term1 is False
    _, r2, term2, _, info = env.step(1)
    assert term2 is True                              # k=2 → épisode fini
    assert env.action_masks()[0] is False or env.action_masks()[0] == False
    assert "l:0" in info["failed"] and "l:1" in info["failed"]