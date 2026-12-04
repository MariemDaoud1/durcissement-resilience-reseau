"""Étude d'ablation de l'attaquant : de la version précédente à la v3, composant par composant.

Mêmes 40 petits réseaux inconnus que la partie A de benchmark_attack (optimum exhaustif connu).
Variantes :
  A0  Glouton guidé par l'ancien évaluateur (déconnexion seule), mesuré avec saturation
  A1  GNN v3 non entraîné + recherche complète          (apport de l'apprentissage)
  A2  GNN v3 entraîné par PPO (recette précédente) + recherche complète
  A3  GNN v3 (imitation) + recherche guidée v2 (faisceau 1, sans échange)
  A4  GNN v3 (imitation) + faisceau 4, sans échange
  A5  GNN v3 (imitation) + faisceau 4 + recherche locale  (système final)
Plus : part des scénarios où la saturation change le dommage, et vérification de
l'encadrement déconnexion <= exact <= Fast ECMP sur 200 scénarios.

Lancer après benchmark_attack : python -m scripts.ablation_attack
Sortie : results/ablation_attack.csv / .md
"""
from __future__ import annotations

import csv
import os
import random
import time

import torch

from resilience.attack.baselines import greedy_attack
from resilience.contracts import FailureModel, Scenario
from resilience.data.generate import mixed_library, random_topology, random_traffic, topology_library
from resilience.evaluation.counting import CountingEvaluator
from resilience.evaluation.exact_flow import ExactFlowEvaluator
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator
from resilience.rl.policy import GNNPolicy, load_policy
from resilience.rl.search import gnn_search_attack
from resilience.rl.train_gnn import train

KS = (2, 3)


def optima():
    ref = {}
    with open("results/benchmark_attack.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["part"] == "A" and r["method"] == "Exhaustif":
                ref[(r["network"], int(r["k"]))] = float(r["damage"])
    return ref


def ppo_policy():
    # recette d'entraînement précédente : PPO, 100 itérations x 8 épisodes, k=2
    torch.manual_seed(0); random.seed(0)
    lib = topology_library(30, sizes=(6, 8, 10, 12, 14), seed=0)
    fm = FailureModel(k=2, allowed_kinds=("link",), eval_budget=5000)
    t = time.perf_counter()
    pol, _ = train(GNNPolicy(), lib, fm, FastEcmpEvaluator(), iters=100, episodes_per_iter=8,
                   lr=1e-3, seed=0)
    pol.eval()
    return pol, time.perf_counter() - t


def main():
    torch.set_num_threads(1)
    ref = optima()
    v3 = load_policy("models/attacker_gnn_v3.pt")
    torch.manual_seed(123)
    untrained = GNNPolicy().eval()
    ppo, ppo_time = ppo_policy()
    print(f"PPO (recette précédente) entraîné en {ppo_time:.0f}s", flush=True)

    fast, fast_old = FastEcmpEvaluator(), FastEcmpEvaluator(congestion=False)
    variants = {
        "A0 Glouton, ancien évaluateur": lambda t, tm, fm, ev: fast.evaluate(
            t, tm, greedy_attack(t, tm, fm, fast_old).scenario),
        "A1 GNN non entraîné + recherche": lambda t, tm, fm, ev: gnn_search_attack(
            untrained, t, tm, fm, ev),
        "A2 GNN PPO + recherche": lambda t, tm, fm, ev: gnn_search_attack(ppo, t, tm, fm, ev),
        "A3 GNN v3 + guidé v2 (faisceau 1)": lambda t, tm, fm, ev: gnn_search_attack(
            v3, t, tm, fm, ev, beam=1, swap_rounds=0),
        "A4 GNN v3 + faisceau 4": lambda t, tm, fm, ev: gnn_search_attack(
            v3, t, tm, fm, ev, beam=4, swap_rounds=0),
        "A5 GNN v3 + faisceau 4 + échanges": lambda t, tm, fm, ev: gnn_search_attack(
            v3, t, tm, fm, ev),
    }
    rows = []
    for topo, tm in mixed_library(40, sizes=(10, 12, 14), seed=90_000):
        for k in KS:
            fm = FailureModel(k=k, allowed_kinds=("link",), eval_budget=10**7)
            opt = ref[(topo.name, k)]
            for name, fn in variants.items():
                ev = CountingEvaluator(fast)
                r = fn(topo, tm, fm, ev)
                rows.append({"variant": name, "network": topo.name, "k": k, "damage": r.damage,
                             "opt": opt, "evals": ev.calls})
    os.makedirs("results", exist_ok=True)
    with open("results/ablation_attack.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

    # encadrement des évaluateurs et part des scénarios où la saturation compte
    ex = ExactFlowEvaluator()
    rng = random.Random(0)
    viol = cong = 0
    gaps = []
    for i in range(200):
        t = random_topology(rng.choice([6, 8, 10]), i, "G", seed=i)
        x = random_traffic(t, n_demands=6, seed=i, scale=1.5)
        sc = Scenario(frozenset(f"l:{j}" for j in rng.sample(range(len(t.edges)), 2)))
        a, b, c = (fast_old.evaluate(t, x, sc).damage, ex.evaluate(t, x, sc).damage,
                   fast.evaluate(t, x, sc).damage)
        viol += not (a <= b + 1e-6 <= c + 2e-6)
        cong += c > a + 1e-9
        gaps.append(c - b)

    md = ["# Ablation de l'attaquant", "",
          "| Variante | k | % de l'optimum | Optimum atteint | Évaluations |",
          "|---|---:|---:|---:|---:|"]
    for name in variants:
        for k in KS:
            g = [r for r in rows if r["variant"] == name and r["k"] == k]
            u = [r for r in g if r["opt"] > 1e-9]
            pct = sum(r["damage"] / r["opt"] for r in u) / len(u)
            hit = sum(r["damage"] >= r["opt"] - 1e-9 for r in g) / len(g)
            ev = sum(r["evals"] for r in g) / len(g)
            md.append(f"| {name} | {k} | {pct:.1%} | {hit:.0%} | {ev:.0f} |")
    md += ["", f"Évaluateurs (200 scénarios k=2) : violations de l'encadrement = {viol}, "
               f"saturation déterminante = {cong}/200, écart moyen Fast-Exact = "
               f"{sum(gaps) / len(gaps):.4f}", f"Temps d'entraînement PPO : {ppo_time:.0f} s"]
    with open("results/ablation_attack.md", "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
