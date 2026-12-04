"""Attaque GNN + recherche : le GNN propose, l'évaluateur tranche.

1. Recherche en faisceau (beam) : on garde les `beam` meilleurs ensembles partiels à chaque
   étape ; chacun n'étend que vers les `shortlist` liens les mieux classés par le GNN.
2. Recherche locale (1-échange) : on remplace un lien du meilleur scénario par un lien proposé
   par le GNN tant que le dommage augmente. Corrige les choix myopes (deux liens inoffensifs
   séparément mais mortels ensemble), que le glouton ne voit pas.

Coût : ~k·beam·shortlist + échanges appels à l'évaluateur, au lieu de k·|E| pour le glouton.
"""
from __future__ import annotations
from dataclasses import replace
import torch
from resilience.contracts import Scenario
from resilience.evaluation.counting import CountingEvaluator
from resilience.rl.features import to_graph_data


def _sev(r):
    return (r.damage, r.mlu)


@torch.no_grad()
def _ranked(policy, topo, traffic, failed: frozenset, n: int) -> list[int]:
    data = to_graph_data(topo, traffic, Scenario(failed))
    available = torch.where(data.link_mask)[0]
    if available.numel() == 0:
        return []
    logits, _ = policy(data)
    order = torch.argsort(logits[available], descending=True)[:n]
    return available[order].tolist()


@torch.no_grad()
def gnn_search_attack(policy, topo, traffic, fm, evaluator, shortlist: int = 8,
                      beam: int = 4, swap_rounds: int = 2):
    if tuple(fm.allowed_kinds) != ("link",):
        raise ValueError("L'attaque GNN prend en charge les pannes de liens uniquement.")
    ev = evaluator if isinstance(evaluator, CountingEvaluator) else CountingEvaluator(evaluator)
    start_calls = ev.calls

    states = [(frozenset(), ev.evaluate(topo, traffic, Scenario()))]
    k = min(fm.k, len(topo.edges))
    for _ in range(k):
        cands: dict[frozenset, object] = {}
        for failed, _r in states:
            for a in _ranked(policy, topo, traffic, failed, shortlist):
                s = failed | {f"l:{a}"}
                if s not in cands:
                    cands[s] = ev.evaluate(topo, traffic, Scenario(s))
        if not cands:
            break
        states = sorted(cands.items(), key=lambda kv: _sev(kv[1]), reverse=True)[:beam]

    best_set, best = states[0]
    # recherche locale : 1-échange guidé par le GNN
    for _ in range(swap_rounds):
        improved = False
        for el in sorted(best_set):
            rest = best_set - {el}
            for a in _ranked(policy, topo, traffic, rest, shortlist):
                s = rest | {f"l:{a}"}
                if s == best_set or len(s) != len(best_set):
                    continue
                r = ev.evaluate(topo, traffic, Scenario(s))
                if _sev(r) > _sev(best):
                    best_set, best, improved = s, r, True
                    break
            if improved:
                break
        if not improved:
            break
    return replace(best, meta={**best.meta, "evals": float(ev.calls - start_calls)})
