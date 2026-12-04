"""Pré-entraînement par imitation de l'OPTIMUM certifié.

Sur de petits réseaux on énumère TOUS les ensembles de k pannes : on connaît donc, pour un état
F (liens déjà coupés) et chaque lien a, la valeur optimale Q(F, a) = meilleur dommage atteignable
en coupant a puis en complétant au mieux. Le GNN apprend à classer les liens selon Q ; il
généralise ensuite à de grands réseaux où l'énumération est impossible.
"""
from __future__ import annotations
import itertools
import math
import random
import torch
import torch.nn.functional as F
from resilience.contracts import Scenario
from resilience.rl.features import to_graph_data


def severity(r) -> float:
    # dommage d'abord ; la MLU ne sert qu'à départager
    return r.damage + 1e-3 * min(r.mlu, 10.0)


def exhaustive_table(topo, traffic, k: int, evaluator) -> dict[frozenset, float]:
    E = len(topo.edges)
    return {frozenset(c): severity(evaluator.evaluate(
                topo, traffic, Scenario(frozenset(f"l:{i}" for i in c))))
            for c in itertools.combinations(range(E), k)}


def q_values(table: dict[frozenset, float], failed: frozenset, n_links: int) -> dict[int, float]:
    q: dict[int, float] = {}
    for s, v in table.items():
        if failed <= s:
            for a in s - failed:
                if v > q.get(a, -1.0):
                    q[a] = v
    return q


def build_examples(topo, traffic, k: int, evaluator, tau: float = 0.02,
                   n_random_states: int = 2, seed: int = 0):
    """Exemples (graphe, cible) : état vide, préfixes de l'optimum, et quelques préfixes
    d'autres bons scénarios (les états que visite la recherche en faisceau)."""
    rng = random.Random(seed)
    table = exhaustive_table(topo, traffic, k, evaluator)
    if not table:
        return [], 0.0
    ranked = sorted(table, key=table.get, reverse=True)
    best = ranked[0]
    states = {frozenset()}
    order = list(best); rng.shuffle(order)
    for j in range(1, k):
        states.add(frozenset(order[:j]))
    for s in rng.sample(ranked[:10], min(n_random_states, len(ranked[:10]))):
        o = list(s); rng.shuffle(o)
        for j in range(1, k):
            states.add(frozenset(o[:j]))

    out = []
    E = len(topo.edges)
    for st in states:
        q = q_values(table, st, E)
        if not q:
            continue
        qmax = max(q.values())
        target = torch.zeros(E)
        for a, v in q.items():
            target[a] = math.exp((v - qmax) / tau)
        target /= target.sum()
        data = to_graph_data(topo, traffic, Scenario(frozenset(f"l:{i}" for i in st)))
        data.target = target
        out.append(data)
    return out, table[best]


def imitation_loss(policy, data) -> torch.Tensor:
    logits, _ = policy(data)
    logits = logits.masked_fill(~data.link_mask, -1e9)
    return -(data.target * F.log_softmax(logits, dim=0)).sum()


def train_imitation(policy, examples, epochs: int = 40, lr: float = 1e-3,
                    batch: int = 32, seed: int = 0, log=None):
    rng = random.Random(seed)
    torch.manual_seed(seed)
    optim = torch.optim.Adam(policy.parameters(), lr=lr, weight_decay=1e-5)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(optim, T_max=epochs)
    history = []
    for ep in range(epochs):
        policy.train()
        idx = list(range(len(examples))); rng.shuffle(idx)
        tot = 0.0
        for b in range(0, len(idx), batch):
            loss = torch.stack([imitation_loss(policy, examples[i]) for i in idx[b:b + batch]]).mean()
            optim.zero_grad(); loss.backward()
            torch.nn.utils.clip_grad_norm_(policy.parameters(), 1.0)
            optim.step()
            tot += float(loss) * len(idx[b:b + batch])
        sched.step()
        history.append(tot / max(1, len(idx)))
        if log:
            log(ep, history[-1])
    policy.eval()
    return policy, history
