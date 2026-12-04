from __future__ import annotations
import random
import torch
from resilience.contracts import Scenario
from resilience.rl.features import to_graph_data


def _severity(r) -> float:
    return r.damage + 0.1 * r.mlu          


def rollout_episode(policy, topo, traffic, fm, evaluator):
    """Un épisode : l'agent casse k liens, un par un.
    Renvoie les transitions (data, action, log-proba, valeur, retour cumulé)."""
    
    failed: set[str] = set()
    prev = _severity(evaluator.evaluate(topo, traffic, Scenario(frozenset())))
    raw = []
    for _ in range(fm.k):
        data = to_graph_data(topo, traffic, Scenario(frozenset(failed)))
        if not bool(data.link_mask.any()):          # plus rien à attaquer
            break
        logits, value = policy(data)
        dist = torch.distributions.Categorical(logits=logits)
        a = dist.sample()
        logp = dist.log_prob(a)

        failed.add(f"l:{int(a.item())}")
        cur = _severity(evaluator.evaluate(topo, traffic, Scenario(frozenset(failed))))
        raw.append((data, a.detach(), logp.detach(), value.detach(), cur - prev))
        prev = cur

    # retours cumulés
    transitions, G = [], 0.0
    for (data, a, logp, val, r) in reversed(raw):
        G += r
        transitions.insert(0, (data, a, logp, val, G))
    return transitions


def ppo_update(policy, optim, buffer, clip=0.2, vcoef=0.5, ecoef=0.01, epochs=4):
    returns = torch.tensor([t[4] for t in buffer], dtype=torch.float)
    old_values = torch.stack([t[3] for t in buffer])
    old_logps = torch.stack([t[2] for t in buffer])
    adv = returns - old_values
    adv = (adv - adv.mean()) / (adv.std() + 1e-8)       

    last = 0.0
    for _ in range(epochs):
        logps, values, ents = [], [], []
        for (data, a, _, _, _) in buffer:
            lp, ent, val = policy.evaluate(data, a)
            logps.append(lp); values.append(val); ents.append(ent)
        logps, values, ents = torch.stack(logps), torch.stack(values), torch.stack(ents)

        ratio = torch.exp(logps - old_logps)
        surr = torch.min(ratio * adv, torch.clamp(ratio, 1 - clip, 1 + clip) * adv)
        loss = -surr.mean() + vcoef * ((returns - values) ** 2).mean() - ecoef * ents.mean()

        optim.zero_grad(); loss.backward(); optim.step()
        last = float(loss.item())
    return last


def train(policy, library, fm, evaluator, iters=150, episodes_per_iter=8,
          lr=3e-4, seed=0):
    # Entraîne la politique GNN sur une bibliothèque de topologies variées
    random.seed(seed); torch.manual_seed(seed)
    optim = torch.optim.Adam(policy.parameters(), lr=lr)
    history = []
    for _ in range(iters):
        buffer = []
        for _ in range(episodes_per_iter):
            topo, traffic = random.choice(library)        # réseau différent à chaque fois
            buffer.extend(rollout_episode(policy, topo, traffic, fm, evaluator))
        if buffer:
            history.append(ppo_update(policy, optim, buffer))
    return policy, history
