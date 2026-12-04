"""Attaquant v3 : recherche guidée, cache d'évaluation, cibles d'imitation, générateur."""
import itertools
import networkx as nx
import torch
from resilience.attack.baselines import greedy_attack
from resilience.contracts import FailureModel, Scenario
from resilience.data.generate import FAMILIES, family_topology, mixed_library, scaled_traffic
from resilience.evaluation.counting import CountingEvaluator
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator, ecmp_route
from resilience.rl.imitation import build_examples, exhaustive_table, imitation_loss, q_values
from resilience.rl.policy import GNNPolicy, load_policy, save_policy
from resilience.rl.search import gnn_search_attack

FM2 = FailureModel(k=2, allowed_kinds=("link",), eval_budget=10_000)


def test_familles_connexes():
    for fam in FAMILIES:
        t = family_topology(12, 0, fam, family=fam, seed=1)
        g = nx.Graph(); g.add_nodes_from(t.nodes); g.add_edges_from(t.edges)
        assert nx.is_connected(g), fam


def test_trafic_dimensionne_a_la_mlu_cible():
    t = family_topology(10, 0, "w", family="waxman", seed=2)
    tm = scaled_traffic(t, n_demands=15, target_mlu=0.7, seed=2)
    r = ecmp_route(t, tm, Scenario())
    mlu = max(r.load.get(i, 0) / t.capacity[e] for i, e in enumerate(t.edges))
    assert abs(mlu - 0.7) < 0.01


def test_cache_ne_recalcule_pas():
    topo, tm = mixed_library(1, seed=3)[0]
    ev = CountingEvaluator(FastEcmpEvaluator())
    sc = Scenario(frozenset({"l:0"}))
    a = ev.evaluate(topo, tm, sc); b = ev.evaluate(topo, tm, sc)
    assert a is b and ev.calls == 1


def test_recherche_respecte_k_et_compte_les_appels():
    topo, tm = mixed_library(1, sizes=(12,), seed=4)[0]
    r = gnn_search_attack(GNNPolicy(), topo, tm, FM2, FastEcmpEvaluator(), beam=3, shortlist=4)
    assert len(r.scenario) == 2
    assert 0 < r.meta["evals"] <= 1 + 2 * 3 * 4 + 2 * 2 * 4


def test_recherche_avec_shortlist_complete_atteint_l_optimum():
    # shortlist = tous les liens + faisceau large : la recherche devient exhaustive pour k=2
    topo, tm = mixed_library(1, sizes=(8,), seed=5)[0]
    ev = FastEcmpEvaluator()
    E = len(topo.edges)
    opt = max(ev.evaluate(topo, tm, Scenario(frozenset(f"l:{i}" for i in c))).damage
              for c in itertools.combinations(range(E), 2))
    r = gnn_search_attack(GNNPolicy(), topo, tm, FM2, ev, shortlist=E, beam=E)
    assert abs(r.damage - opt) < 1e-9


def test_q_values_et_cible_d_imitation():
    topo, tm = mixed_library(1, sizes=(8,), seed=6)[0]
    ev = FastEcmpEvaluator()
    table = exhaustive_table(topo, tm, 2, ev)
    q = q_values(table, frozenset(), len(topo.edges))
    assert max(q.values()) == max(table.values())
    ex, best = build_examples(topo, tm, 2, ev)
    assert ex and all(abs(float(d.target.sum()) - 1) < 1e-5 for d in ex)
    loss = imitation_loss(GNNPolicy(), ex[0])
    assert torch.isfinite(loss) and loss.item() >= 0


def test_sauvegarde_et_rechargement(tmp_path):
    pol = GNNPolicy(hidden=32, layers=2)
    p = tmp_path / "m.pt"
    save_policy(pol, str(p))
    pol2 = load_policy(str(p))
    topo, tm = mixed_library(1, seed=7)[0]
    from resilience.rl.features import to_graph_data
    d = to_graph_data(topo, tm, Scenario())
    pol.eval()
    assert torch.allclose(pol(d)[0], pol2(d)[0])
