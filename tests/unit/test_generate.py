import networkx as nx
from resilience.data.generate import random_topology, random_traffic, topology_library


def test_topologie_connexe():
    topo = random_topology(8, 1, "G", seed=0)
    g = nx.Graph(); g.add_nodes_from(topo.nodes); g.add_edges_from(topo.edges)
    assert nx.is_connected(g)                          
    assert len(topo.edges) >= len(topo.nodes) - 1

def test_reseaux_distincts():
    a = random_topology(8, 1, "A", seed=1)
    b = random_topology(8, 2, "B", seed=2)
    assert a.edges != b.edges                          

def test_bibliotheque_et_trafic():
    lib = topology_library(5, seed=0)
    assert len(lib) == 5
    topo, tm = lib[0]
    assert tm.total > 0 and len(topo.edges) > 0