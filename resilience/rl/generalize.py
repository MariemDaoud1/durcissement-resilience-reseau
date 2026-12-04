from __future__ import annotations
import torch
from resilience.contracts import Scenario
from resilience.rl.features import to_graph_data
from resilience.attack.baselines import greedy_attack


@torch.no_grad()
def gnn_attack(policy, topo, traffic, fm, evaluator, n_samples=1, seed=0):
    # L'agent propose des scénarios de panne, on garde le meilleur.
    torch.manual_seed(seed)
    best = evaluator.evaluate(topo, traffic, Scenario(frozenset()))
    use_greedy = n_samples <= 1
    for _ in range(max(1, n_samples)):
        failed: set[str] = set()
        for _ in range(fm.k):
            data = to_graph_data(topo, traffic, Scenario(frozenset(failed)))
            if not bool(data.link_mask.any()):
                break
            failed.add(f"l:{policy.act(data, greedy=use_greedy)}")
        r = evaluator.evaluate(topo, traffic, Scenario(frozenset(failed)))
        if (r.damage, r.mlu) > (best.damage, best.mlu):
            best = r
    return best


@torch.no_grad()
def guided_gnn_attack(policy, topo, traffic, fm, evaluator, shortlist=8):
    if fm.allowed_kinds != ("link",):
        raise ValueError("L’attaque GNN guidée prend en charge les pannes de liens uniquement.")
    failed: set[str] = set()
    result = evaluator.evaluate(topo, traffic, Scenario())
    for _ in range(fm.k):
        data = to_graph_data(topo, traffic, Scenario(frozenset(failed)))
        logits, _ = policy(data)
        available = torch.where(data.link_mask)[0]
        if available.numel() == 0:
            break
        ranked = available[torch.argsort(logits[available], descending=True)[:shortlist]]
        best_result, best_link = None, None
        for action in ranked.tolist():
            candidate = failed | {f"l:{action}"}
            candidate_result = evaluator.evaluate(
                topo, traffic, Scenario(frozenset(candidate)))
            if best_result is None or (candidate_result.damage, candidate_result.mlu) > (
                    best_result.damage, best_result.mlu):
                best_result, best_link = candidate_result, action
        failed.add(f"l:{best_link}")
        result = best_result
    return result


def compare(policy, library, fm, evaluator, n_samples=32):
    # Réseau par réseau : argmax (1 tirage) vs proposer+valider (n tirages) vs glouton.
    rows = []
    for topo, traffic in library:
        argmax = gnn_attack(policy, topo, traffic, fm, evaluator, n_samples=1)
        propose = gnn_attack(policy, topo, traffic, fm, evaluator, n_samples=n_samples)
        glouton = greedy_attack(topo, traffic, fm, evaluator)
        rows.append({"reseau": topo.name,
                     "argmax": argmax.damage,
                     "gnn": propose.damage,
                     "glouton": glouton.damage})
    return rows
