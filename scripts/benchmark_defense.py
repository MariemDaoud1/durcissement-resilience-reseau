"""Benchmark du défenseur : même budget pour tous, même juge (pire cas CERTIFIÉ).

Budget : B renforcements, chacun = +DELTA de capacité sur un lien OU un nouveau lien de
capacité DELTA (coût 1 chacun). Après chaque plan, le réseau renforcé est attaqué de façon
EXHAUSTIVE en routage optimal (flot exact) : on obtient le vrai pire dommage N-k.

Défenseurs comparés :
  - Aucun            : réseau d'origine
  - Aléatoire        : B renforcements tirés au hasard (moyenne sur 3 tirages)
  - Liens chargés    : règle d'opérateur — +capacité sur les B liens les plus chargés
  - Glouton (v2)     : défenseur précédent du projet (évaluateur rapide + attaque GNN guidée)
  - Glouton exact    : même glouton, mais chaque candidat est jugé en flot exact
  - Robuste (MILP)   : notre boucle attaquant <-> défenseur (double oracle + MILP)

Lancer : python -m scripts.benchmark_defense   (variables : N, K, BUDGET)
Sorties : results/benchmark_defense.md / .csv
"""
from __future__ import annotations

import csv
import os
import random
import time

import torch

from resilience.contracts import FailureModel, Scenario
from resilience.data.generate import mixed_library
from resilience.defense.reinforce import Reinforcement, greedy_defense, _candidates
from resilience.defense.robust import apply_plan, exact_attack, robust_defense
from resilience.evaluation.exact_flow import ExactFlowEvaluator
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator, ecmp_route
from resilience.rl.generalize import guided_gnn_attack
from resilience.rl.policy import load_policy

N = int(os.environ.get("N", 12))
K = int(os.environ.get("K", 2))
BUDGET = int(os.environ.get("BUDGET", 3))
DELTA = 5.0
MODEL = os.environ.get("MODEL", "models/attacker_gnn_v3.pt")


def certified_worst(topo, tm, fm):
    ex = ExactFlowEvaluator()
    worst, cert = exact_attack(topo, tm, fm, exhaustive_limit=10**9, evaluator=ex)
    return worst.damage


def mean_damage(topo, tm, fm, n=40, seed=0):
    # dommage moyen sur des scénarios de k pannes tirés au hasard (robustesse « typique »)
    rng = random.Random(seed)
    ex = ExactFlowEvaluator()
    E = len(topo.edges)
    tot = 0.0
    for _ in range(n):
        c = rng.sample(range(E), min(fm.k, E))
        tot += ex.evaluate(topo, tm, Scenario(frozenset(f"l:{i}" for i in c))).damage
    return tot / n


def plan_random(topo, tm, fm, seed):
    rng = random.Random(seed)
    cands = _candidates(topo, DELTA, DELTA)
    return rng.sample(cands, min(BUDGET, len(cands)))


def plan_hot_links(topo, tm, fm):
    r = ecmp_route(topo, tm, Scenario())
    util = sorted(range(len(topo.edges)),
                  key=lambda i: r.load.get(i, 0.0) / topo.capacity[topo.edges[i]], reverse=True)
    return [Reinforcement("capacity", topo.edges[i], DELTA) for i in util[:BUDGET]]


def plan_greedy(topo, tm, fm, policy, evaluator):
    attacker = lambda t, x, f, ev: guided_gnn_attack(policy, t, x, f, ev)
    plan, _, _ = greedy_defense(topo, tm, fm, evaluator, budget=BUDGET, delta=DELTA,
                                new_link_cap=DELTA, attacker=attacker)
    return plan


def main():
    torch.set_num_threads(1)
    policy = load_policy(MODEL)
    fm = FailureModel(k=K, allowed_kinds=("link",), eval_budget=10**7)
    lib = mixed_library(N, sizes=(10, 12), seed=123)
    rows = []
    for topo, tm in lib:
        base = {"network": topo.name, "nodes": len(topo.nodes), "links": len(topo.edges)}

        def record(name, plan_fn):
            t = time.perf_counter()
            plan = plan_fn()
            dt = time.perf_counter() - t
            reinforced = apply_plan(topo, plan)
            rows.append({**base, "method": name, "worst": certified_worst(reinforced, tm, fm),
                         "mean": mean_damage(reinforced, tm, fm), "moves": len(plan),
                         "time": dt, "plan": "; ".join(r.describe() for r in plan)})

        record("Aucun", lambda: [])
        for s in range(3):
            record("Aléatoire", lambda s=s: plan_random(topo, tm, fm, s))
        record("Liens chargés", lambda: plan_hot_links(topo, tm, fm))
        record("Glouton (v2)", lambda: plan_greedy(topo, tm, fm, policy, FastEcmpEvaluator()))
        record("Glouton exact", lambda: plan_greedy(topo, tm, fm, policy, ExactFlowEvaluator()))
        record("Robuste (MILP)", lambda: robust_defense(
            topo, tm, fm, budget=BUDGET, delta=DELTA, new_link_cap=DELTA, policy=policy).plan)
        last = {r["method"]: r["worst"] for r in rows if r["network"] == topo.name}
        print(f"{topo.name}: " + " | ".join(f"{m} {v:.3f}" for m, v in last.items()), flush=True)

    os.makedirs("results", exist_ok=True)
    with open("results/benchmark_defense.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)

    order = ["Aucun", "Aléatoire", "Liens chargés", "Glouton (v2)", "Glouton exact", "Robuste (MILP)"]
    nets = sorted({r["network"] for r in rows})
    md = ["# Benchmark du défenseur", "",
          f"{N} réseaux inconnus (10–12 nœuds, 5 familles), critère N-{K}, budget = {BUDGET} "
          f"renforcements (+{DELTA:g} de capacité ou nouveau lien de capacité {DELTA:g}). "
          "Juge commun : attaque **exhaustive** en routage optimal (flot exact) après "
          "renforcement — le pire dommage est donc certifié, pas estimé.", "",
          "| Défenseur | Pire dommage N-k (certifié) | Réduction vs aucun | Dommage moyen (k pannes aléatoires) | "
          "Meilleur ou égal au meilleur | Temps moy. (s) |",
          "|---|---:|---:|---:|---:|---:|"]
    best_by_net = {n: min(r["worst"] for r in rows if r["network"] == n) for n in nets}
    none_avg = sum(r["worst"] for r in rows if r["method"] == "Aucun") / len(nets)
    for m in order:
        g = [r for r in rows if r["method"] == m]
        per_net = {}
        for r in g:
            per_net.setdefault(r["network"], []).append(r)
        worst = sum(sum(x["worst"] for x in v) / len(v) for v in per_net.values()) / len(per_net)
        mean = sum(sum(x["mean"] for x in v) / len(v) for v in per_net.values()) / len(per_net)
        wins = sum(sum(x["worst"] for x in v) / len(v) <= best_by_net[n] + 1e-6
                   for n, v in per_net.items())
        tm_ = sum(r["time"] for r in g) / len(g)
        red = (none_avg - worst) / none_avg if none_avg > 0 else 0.0
        md.append(f"| {m} | {worst:.3f} | {red:.0%} | {mean:.3f} | {wins}/{len(nets)} | {tm_:.1f} |")
    md += ["", "## Détail par réseau (pire dommage certifié)", "",
           "| Réseau | " + " | ".join(order) + " |", "|---|" + "---:|" * len(order)]
    for n in nets:
        vals = []
        for m in order:
            g = [r["worst"] for r in rows if r["network"] == n and r["method"] == m]
            vals.append(f"{sum(g) / len(g):.3f}")
        md.append(f"| {n} | " + " | ".join(vals) + " |")
    with open("results/benchmark_defense.md", "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
