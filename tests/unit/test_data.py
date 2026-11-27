from resilience.data.topology import load_edgelist
from resilience.data.traffic import random_traffic


def test_chargement_coherent():
    topo = load_edgelist("data_assets/reseau.csv", 1, "MonReseau")
    assert len(topo.nodes) == 5
    assert len(topo.edges) == 6
    tm = random_traffic(topo)
    assert tm.total > 0