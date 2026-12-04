"""Régressions : identifiants de nœuds quelconques, liens inversés/doublons."""
from resilience.contracts import Topology, TrafficMatrix, FailureModel, Scenario
from resilience.data.topology import load_edgelist
from resilience.defense.reinforce import greedy_defense
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator
from resilience.rl.features import to_graph_data
from resilience.rl.generalize import guided_gnn_attack
from resilience.rl.policy import GNNPolicy


def _topo_ids_1_a_5():
    edges = ((1, 2), (1, 3), (2, 3), (2, 4), (3, 5), (4, 5))
    return Topology(graph_id=1, name="ids", nodes=(1, 2, 3, 4, 5), edges=edges,
                    capacity={e: 10.0 for e in edges}, weight={e: 1.0 for e in edges})


def test_features_avec_noeuds_non_contigus():
    topo = _topo_ids_1_a_5()
    tm = TrafficMatrix({(1, 5): 3.0, (2, 4): 2.0, (1, 9): 1.0})   # 9 : nœud orphelin
    data = to_graph_data(topo, tm, Scenario())
    assert data.x.shape[0] == 5
    assert int(data.link_endpoints.max()) == 4
    assert int(data.edge_index.max()) == 4


def test_attaque_gnn_avec_noeuds_non_contigus():
    topo = _topo_ids_1_a_5()
    tm = TrafficMatrix({(1, 5): 3.0, (2, 4): 2.0})
    fm = FailureModel(k=2, allowed_kinds=("link",), eval_budget=100)
    res = guided_gnn_attack(GNNPolicy(), topo, tm, fm, FastEcmpEvaluator())
    assert len(res.scenario) == 2


def test_edgelist_normalise_les_liens(tmp_path):
    f = tmp_path / "r.csv"
    f.write_text("u,v,capacity,weight\n3,1,5,1\n1,3,7,1\n2,1,4,1\n2,3,4,1\n")
    topo = load_edgelist(str(f), 1, "r")
    assert topo.edges == ((1, 3), (1, 2), (2, 3))      # (3,1) -> (1,3) ; doublon ignoré
    tm = TrafficMatrix({(1, 2): 6.0})
    fm = FailureModel(k=1, allowed_kinds=("link",), eval_budget=100)
    plan, _, _ = greedy_defense(topo, tm, fm, FastEcmpEvaluator(), budget=1)
    assert isinstance(plan, list)                       # plus de KeyError
