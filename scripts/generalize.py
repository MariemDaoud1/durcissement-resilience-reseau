import random
import torch
from resilience.contracts import FailureModel
from resilience.data.generate import topology_library
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator
from resilience.RL.policy import GNNPolicy
from resilience.RL.train_gnn import train
from resilience.RL.generalize import gnn_attack, compare

fm = FailureModel(k=2, allowed_kinds=("link",), eval_budget=5000)
ev = FastEcmpEvaluator()

libA = topology_library(12, sizes=(6, 8, 10), seed=0)      # réseaux d'ENTRAÎNEMENT
libB = topology_library(6, sizes=(7, 9, 11), seed=999)     # réseaux JAMAIS VUS (autres tailles)


def score_train(pol):
    # performance moyenne sur les réseaux d'ENTRAÎNEMENT (sert à la sélection, pas de triche)
    return sum(gnn_attack(pol, t, tr, fm, ev, n_samples=1).damage for t, tr in libA) / len(libA)


K = 4
print(f"Entraînement de {K} modèles (seeds différents), on garde le meilleur sur le TRAIN...")
best_pol, best_sc = None, -1.0
for s in range(K):
    torch.manual_seed(s); random.seed(s)        # seed AVANT la création du modèle (la clé !)
    pol = GNNPolicy()
    pol, _ = train(pol, libA, fm, ev, iters=600, episodes_per_iter=32, lr=1e-3, seed=s)
    sc = score_train(pol)
    print(f"  seed {s}: dommage moyen sur le train = {sc:.3f}")
    if sc > best_sc:
        best_pol, best_sc = pol, sc
policy = best_pol
print(f"-> meilleur modèle retenu (score train = {best_sc:.3f})\n")

print("=== Test sur des réseaux JAMAIS VUS (seed=999, tailles 7/9/11) ===")
print(f"{'réseau':<8}{'GNN argmax':>12}{'GNN propose':>13}{'glouton':>10}")
rows = compare(policy, libB, fm, ev, n_samples=32)
ta = tp = tg = 0.0
for r in rows:
    ta += r["argmax"]; tp += r["gnn"]; tg += r["glouton"]
    print(f"{r['reseau']:<8}{r['argmax']:>12.3f}{r['gnn']:>13.3f}{r['glouton']:>10.3f}")
print("-" * 43)
print(f"{'moyenne':<8}{ta/len(rows):>12.3f}{tp/len(rows):>13.3f}{tg/len(rows):>10.3f}")

ratio = tp / tg if tg > 1e-9 else 1.0
print(f"\nGNN 'propose+valide' = {ratio*100:.0f}% des dégâts du glouton sur des réseaux jamais vus.")
if ratio >= 0.9:
    print("=> Généralisation fiable.")
elif ratio >= 0.6:
    print("=> Généralisation réussie, perfectible.")
else:
    print("=> Généralisation insuffisante : plus de seeds / d'itérations.")
