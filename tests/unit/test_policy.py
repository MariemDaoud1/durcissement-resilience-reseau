import torch
from resilience.contracts import Scenario
from resilience.data.generate import random_topology, random_traffic
from resilience.RL.features import to_graph_data
from resilience.RL.policy import GNNPolicy


def _data(n, gid, seed=0, scenario=None):
    topo = random_topology(n, gid, f"G{n}", seed=seed)
    return to_graph_data(topo, random_traffic(topo, seed=seed), scenario or Scenario())


def test_sorties_formes():
    pol = GNNPolicy()
    data = _data(6, 1)
    logits, value = pol(data)
    assert logits.shape == (data.num_links,)
    assert value.dim() == 0                              

def test_lien_en_panne_proba_nulle():
    pol = GNNPolicy()
    data = _data(6, 1, scenario=Scenario(frozenset({"l:0"})))
    logits, _ = pol(data)
    probs = torch.softmax(logits, dim=0)
    assert probs[0].item() == 0.0                         
    assert pol.act(data) != 0                             

def test_meme_politique_toutes_tailles():
    pol = GNNPolicy()
    for n in (6, 9, 12):
        logits, value = pol(_data(n, 2, seed=n))
        probs = torch.softmax(logits, dim=0)
        assert torch.isfinite(value)
        assert abs(probs.sum().item() - 1.0) < 1e-5       