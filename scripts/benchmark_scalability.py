"""Benchmark attacker quality and runtime as synthetic networks grow.

Run with: python -m scripts.benchmark_scalability
Optional environment overrides: SIZES, NETWORKS_PER_SIZE, SAMPLES, TOP_M.
"""
from __future__ import annotations

import os
import time

import torch

from resilience.attack.baselines import greedy_attack
from resilience.contracts import FailureModel
from resilience.data.generate import random_topology, random_traffic
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator
from resilience.rl.generalize import gnn_attack, guided_gnn_attack
from resilience.rl.policy import load_policy

SIZES = tuple(int(value) for value in os.environ.get("SIZES", "20,50,100,200").split(","))
NETWORKS_PER_SIZE = int(os.environ.get("NETWORKS_PER_SIZE", 3))
SAMPLES = int(os.environ.get("SAMPLES", 16))
TOP_M = int(os.environ.get("TOP_M", 8))
FM = FailureModel(k=2, allowed_kinds=("link",), eval_budget=5000)
EVALUATOR = FastEcmpEvaluator()


def timed(call):
    start = time.perf_counter()
    result = call()
    return result, time.perf_counter() - start


def make_networks():
    networks = []
    for size in SIZES:
        for index in range(NETWORKS_PER_SIZE):
            seed = 30_000 + size * 100 + index
            topo = random_topology(size, graph_id=index, name=f"N{size}_{index}", seed=seed)
            traffic = random_traffic(topo, n_demands=20, seed=seed + 1)
            networks.append((size, topo, traffic))
    return networks


def main() -> None:
    torch.set_num_threads(1)
    models = {
        "GNN nouveau": load_policy("models/attacker_gnn_v3.pt"),
    }
    results = []
    for size, topo, traffic in make_networks():
        row = {"size": size, "name": topo.name, "nodes": len(topo.nodes),
               "links": len(topo.edges)}
        (row["greedy"], row["greedy_time"]) = timed(
            lambda: greedy_attack(topo, traffic, FM, EVALUATOR))
        for label, model in models.items():
            name = label.lower().replace(" ", "_")
            (row[f"{name}_argmax"], row[f"{name}_argmax_time"]) = timed(
                lambda model=model: gnn_attack(model, topo, traffic, FM, EVALUATOR,
                                               n_samples=1))
            (row[f"{name}_sampled"], row[f"{name}_sampled_time"]) = timed(
                lambda model=model: gnn_attack(model, topo, traffic, FM, EVALUATOR,
                                               n_samples=SAMPLES))
            row[f"{name}_guided"], row[f"{name}_guided_time"] = timed(
                lambda model=model: guided_gnn_attack(
                    model, topo, traffic, FM, EVALUATOR, shortlist=TOP_M))
        results.append(row)
        print(f"done {topo.name}: links={len(topo.edges)}", flush=True)

    lines = ["# Benchmark de passage à l’échelle", "",
             f"Réseaux synthétiques : tailles {', '.join(map(str, SIZES))} nœuds, "
             f"{NETWORKS_PER_SIZE} par taille, 20 demandes de trafic, k=2.",
             f"GNN échantillonné : {SAMPLES} propositions ; GNN guidé : top-{TOP_M}.",
             "Temps mesuré par méthode, checkpoint déjà chargé, CPU.", "",
             "## Résumé par taille", "",
             "| Nœuds | Méthode | Dommage moyen | Temps moyen (s) | Ratio dommage / glouton | Accélération vs glouton |",
             "|---:|---|---:|---:|---:|---:|"]
    methods = [
        ("GNN nouveau argmax", "gnn_nouveau_argmax", "gnn_nouveau_argmax_time"),
        ("GNN nouveau échantillonné", "gnn_nouveau_sampled", "gnn_nouveau_sampled_time"),
        ("GNN nouveau guidé", "gnn_nouveau_guided", "gnn_nouveau_guided_time"),
        ("Glouton", "greedy", "greedy_time"),
    ]
    for size in SIZES:
        group = [row for row in results if row["size"] == size]
        greedy_damage = sum(row["greedy"].damage for row in group)
        greedy_time = sum(row["greedy_time"] for row in group)
        for label, score_key, time_key in methods:
            damage = sum(row[score_key].damage for row in group)
            elapsed = sum(row[time_key] for row in group)
            ratio = damage / greedy_damage if greedy_damage else float("nan")
            speedup = greedy_time / elapsed if elapsed else float("nan")
            lines.append(f"| {size} | {label} | {damage/len(group):.4f} | "
                         f"{elapsed/len(group):.4f} | {ratio:.1%} | {speedup:.2f}x |")

    lines.extend(["", "## Détail par réseau", "",
                  "| Réseau | Nœuds | Liens | Glouton | Nouveau argmax | Nouveau échantillonné | Nouveau guidé |",
                  "|---|---:|---:|---:|---:|---:|---:|"])
    for row in results:
        lines.append(f"| {row['name']} | {row['nodes']} | {row['links']} | "
                     f"{row['greedy'].damage:.4f} | "
                     f"{row['gnn_nouveau_argmax'].damage:.4f} | "
                     f"{row['gnn_nouveau_sampled'].damage:.4f} | "
                     f"{row['gnn_nouveau_guided'].damage:.4f} |")
    lines.extend(["", "## Précautions", "",
                  "Le ratio de dommage est calculé par taille sur les dommages cumulés ; "
                  "il n’est pas défini si le glouton ne trouve aucun dommage. Les temps "
                  "dépendent de la machine et de la génération synthétique. Ces mesures "
                  "ne représentent pas des réseaux réels.", ""])
    output = "benchmark_scalability.md"
    with open(output, "w", encoding="utf-8") as report:
        report.write("\n".join(lines))
    print(f"Report saved: {output}")


if __name__ == "__main__":
    main()
