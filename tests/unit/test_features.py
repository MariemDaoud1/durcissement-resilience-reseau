from resilience.contracts import Scenario
from resilience.data.generate import random_topology, random_traffic
from resilience.rl.features import to_graph_data, LINK_DIM


def test_formes_de_base():
    topo = random_topology(6, 1, "G", seed=0)
    data = to_graph_data(topo, random_traffic(topo), Scenario())
    assert data.x.shape == (6, 4)                         
    assert data.link_attr.shape == (len(topo.edges), LINK_DIM)  
    assert bool(data.link_mask.all())                     
    assert data.edge_index.shape[0] == 2

def test_lien_en_panne_masque_et_marque():
    topo = random_topology(6, 1, "G", seed=0)
    data = to_graph_data(topo, random_traffic(topo), Scenario(frozenset({"l:0"})))
    assert data.link_mask[0].item() is False              
    assert data.link_attr[0, 2].item() == 1.0             

def test_dimension_fixe_quelle_que_soit_la_taille():
    # LA clé de la généralisation : mêmes dimensions de features
    a = random_topology(6, 1, "A", seed=0)
    b = random_topology(12, 2, "B", seed=0)
    da = to_graph_data(a, random_traffic(a), Scenario())
    db = to_graph_data(b, random_traffic(b), Scenario())
    assert da.x.shape[1] == db.x.shape[1] == 4
    assert da.link_attr.shape[1] == db.link_attr.shape[1] == LINK_DIM