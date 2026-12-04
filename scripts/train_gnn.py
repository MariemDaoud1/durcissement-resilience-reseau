"""Entraîne l'attaquant GNN v3 et le sauvegarde dans models/attacker_gnn_v3.pt.

1. Étiquetage : sur de petits réseaux variés (5 familles), on énumère tous les scénarios de
   k pannes -> valeur optimale de chaque lien (cibles certifiées).
2. Imitation : le GNN apprend à classer les liens comme l'optimum (plusieurs seeds).
3. Sélection sur un jeu de VALIDATION de réseaux plus grands, jamais vus.
4. (option) Affinage PPO : PPO_ITERS > 0.

Variables d'environnement : TRAIN_N, VAL_N, SEEDS, EPOCHS, LR, PPO_ITERS, WORKERS.
Lancer : python -m scripts.train_gnn
"""
from __future__ import annotations

import os
import time
from math import comb
from multiprocessing import Pool

import torch

from resilience.attack.baselines import greedy_attack
from resilience.contracts import FailureModel
from resilience.data.generate import mixed_library
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator
from resilience.rl.imitation import build_examples, train_imitation
from resilience.rl.policy import GNNPolicy, save_policy
from resilience.rl.search import gnn_search_attack

TRAIN_N = int(os.environ.get("TRAIN_N", 400))
VAL_N = int(os.environ.get("VAL_N", 30))
SEEDS = int(os.environ.get("SEEDS", 3))
EPOCHS = int(os.environ.get("EPOCHS", 40))
LR = float(os.environ.get("LR", 1e-3))
PPO_ITERS = int(os.environ.get("PPO_ITERS", 0))
WORKERS = int(os.environ.get("WORKERS", max(1, (os.cpu_count() or 2) - 1)))
KS = (2, 3)
MAX_COMBOS = 2600                      # au-delà, l'énumération exacte est trop chère
CHECKPOINT = "models/attacker_gnn_v3.pt"


def _label(args):
    torch.set_num_threads(1)
    i, topo, tm = args
    ev = FastEcmpEvaluator()
    out = []
    for k in KS:
        if comb(len(topo.edges), k) <= MAX_COMBOS:
            ex, _ = build_examples(topo, tm, k, ev, seed=i)
            out += ex
    return out


def validation(policy, lib, ev) -> float:
    # rapport moyen dommage(GNN+recherche) / dommage(glouton) ; >1 = meilleur que le glouton
    ratios = []
    for topo, tm in lib:
        for k in KS:
            fm = FailureModel(k=k, allowed_kinds=("link",), eval_budget=100_000)
            g = greedy_attack(topo, tm, fm, ev).damage
            s = gnn_search_attack(policy, topo, tm, fm, ev).damage
            ratios.append(s / g if g > 1e-9 else 1.0)
    return sum(ratios) / len(ratios)


def main() -> None:
    t0 = time.perf_counter()
    train_lib = mixed_library(TRAIN_N, sizes=(8, 10, 12, 14), seed=0)
    val_lib = mixed_library(VAL_N, sizes=(16, 20, 24), seed=50_000)
    print(f"train={TRAIN_N} réseaux, validation={VAL_N} (plus grands), seeds={SEEDS}, "
          f"epochs={EPOCHS}, workers={WORKERS}", flush=True)

    with Pool(WORKERS) as pool:
        chunks = pool.map(_label, [(i, t, tm) for i, (t, tm) in enumerate(train_lib)], chunksize=4)
    examples = [e for c in chunks for e in c]
    print(f"{len(examples)} états étiquetés par l'optimum en {time.perf_counter() - t0:.0f}s", flush=True)

    ev = FastEcmpEvaluator()
    best, best_score = None, float("-inf")
    for seed in range(SEEDS):
        torch.manual_seed(seed)
        policy, hist = train_imitation(GNNPolicy(), examples, epochs=EPOCHS, lr=LR, seed=seed)
        if PPO_ITERS > 0:
            from resilience.rl.train_gnn import train
            fm = FailureModel(k=3, allowed_kinds=("link",), eval_budget=100_000)
            policy, _ = train(policy, train_lib, fm, ev, iters=PPO_ITERS,
                              episodes_per_iter=16, lr=LR / 10, seed=seed)
            policy.eval()
        score = validation(policy, val_lib, ev)
        print(f"seed={seed}: loss {hist[0]:.3f}->{hist[-1]:.3f} ; "
              f"validation GNN/glouton = {score:.3f}", flush=True)
        if score > best_score:
            best, best_score = policy, score

    os.makedirs("models", exist_ok=True)
    save_policy(best, CHECKPOINT, validation_ratio_vs_greedy=best_score,
                train_networks=TRAIN_N, epochs=EPOCHS)
    print(f"retenu : validation={best_score:.3f} -> {CHECKPOINT} "
          f"({time.perf_counter() - t0:.0f}s)", flush=True)


if __name__ == "__main__":
    main()
