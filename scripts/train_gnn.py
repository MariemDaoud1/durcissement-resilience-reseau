"""Entraîne la politique GNN d'attaque et sauvegarde le MEILLEUR modèle.

Recette gagnante (identique à scripts/generalize.py) :
  - on fixe la graine AVANT de créer le modèle (sinon forte variance, modèle effondré) ;
  - on entraîne K modèles (graines différentes) et on garde le meilleur sur le TRAIN ;
  - on sauvegarde ce meilleur modèle dans models/attacker_gnn.pt (celui que charge le dashboard).

Usage :
    python -m scripts.train_gnn                 # réglages forts par défaut
    K=6 ITERS=800 python -m scripts.train_gnn   # plus d'entraînement
"""
import os
import random
import time

import torch

from resilience.contracts import FailureModel
from resilience.data.generate import topology_library
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator
from resilience.RL.policy import GNNPolicy
from resilience.RL.train_gnn import train
from resilience.RL.generalize import gnn_attack, compare

# --- réglages (surchargeables par variables d'environnement) -----------------
K = int(os.environ.get("K", 4))                     # nombre de graines (best-of-K)
ITERS = int(os.environ.get("ITERS", 600))           # itérations PPO par modèle
EP = int(os.environ.get("EP", 32))                  # épisodes par itération
LR = float(os.environ.get("LR", 1e-3))

fm = FailureModel(k=2, allowed_kinds=("link",), eval_budget=5000)
ev = FastEcmpEvaluator()

libA = topology_library(12, sizes=(6, 8, 10), seed=0)      # réseaux d'ENTRAÎNEMENT
libB = topology_library(6, sizes=(7, 9, 11), seed=999)     # réseaux JAMAIS VUS


def score_train(pol) -> float:
    # dommage moyen trouvé sur le TRAIN (sert à sélectionner, pas de triche)
    return sum(gnn_attack(pol, t, tr, fm, ev, n_samples=1).damage for t, tr in libA) / len(libA)


def main():
    t0 = time.time()
    print(f"Entraînement de {K} modèles  (iters={ITERS}, episodes/iter={EP}, lr={LR})")
    print("on garde le meilleur sur le TRAIN...\n")

    best_pol, best_sc = None, -1.0
    for s in range(K):
        torch.manual_seed(s)
        random.seed(s)                               # graine AVANT la création du modèle (la clé !)
        pol = GNNPolicy()
        pol, hist = train(pol, libA, fm, ev, iters=ITERS, episodes_per_iter=EP, lr=LR, seed=s)
        sc = score_train(pol)
        flag = "  <= meilleur" if sc > best_sc else ""
        print(f"  seed {s}: dommage moyen (train) = {sc:.3f}   "
              f"perte {hist[0]:.2f}->{hist[-1]:.2f}{flag}")
        if sc > best_sc:
            best_pol, best_sc = pol, sc

    os.makedirs("models", exist_ok=True)
    torch.save(best_pol.state_dict(), "models/attacker_gnn.pt")
    print(f"\n-> meilleur modèle sauvegardé (score train = {best_sc:.3f}) "
          f"dans models/attacker_gnn.pt")

    # --- vérification de généralisation sur des réseaux JAMAIS VUS -----------
    print("\n=== Test sur des réseaux JAMAIS VUS (seed=999, tailles 7/9/11) ===")
    print(f"{'réseau':<8}{'GNN argmax':>12}{'GNN propose':>13}{'glouton':>10}")
    rows = compare(best_pol, libB, fm, ev, n_samples=32)
    ta = tp = tg = 0.0
    for r in rows:
        ta += r["argmax"]; tp += r["gnn"]; tg += r["glouton"]
        print(f"{r['reseau']:<8}{r['argmax']:>12.3f}{r['gnn']:>13.3f}{r['glouton']:>10.3f}")
    n = len(rows)
    print("-" * 43)
    print(f"{'moyenne':<8}{ta/n:>12.3f}{tp/n:>13.3f}{tg/n:>10.3f}")

    ratio = tp / tg if tg > 1e-9 else 1.0
    print(f"\nGNN 'propose+valide' = {ratio*100:.0f}% des dégâts du glouton sur réseaux jamais vus.")
    if ratio >= 0.9:
        print("=> Généralisation fiable.")
    elif ratio >= 0.6:
        print("=> Généralisation réussie, perfectible (augmenter K / ITERS).")
    else:
        print("=> Généralisation insuffisante : augmenter K / ITERS.")
    print(f"\n(terminé en {(time.time()-t0)/60:.1f} min)")


if __name__ == "__main__":
    main()
