"""Benchmark de l'attaquant : qualité (écart à l'optimum certifié) et coût (appels, temps).

Partie A — petits réseaux JAMAIS VUS : l'optimum est calculé par énumération exhaustive.
Partie B — passage à l'échelle (30 à 100+ nœuds) : référence = glouton.

Méthodes comparées (même évaluateur Fast ECMP avec saturation) :
  - Exhaustif      : optimum certifié (partie A seulement)
  - Glouton        : k·|E| évaluations, référence classique
  - Aléatoire      : même nombre d'évaluations que le GNN
  - Centralité     : k liens de plus forte centralité (structurel, ignore le trafic —
                     représentatif des approches « points critiques » purement topologiques)
  - GNN v3         : GNN + faisceau + recherche locale (notre méthode)

Lancer : python -m scripts.benchmark_attack   (variables : SMALL_N, SIZES, PER_SIZE)
Sorties : results/benchmark_attack.md et results/benchmark_attack.csv
"""
from __future__ import annotations

import csv
import itertools
import os
import time
from math import comb

import networkx as nx
import torch

from resilience.attack.baselines import greedy_attack, random_attack
from resilience.contracts import FailureModel, Scenario
from resilience.data.generate import FAMILIES, family_topology, mixed_library, scaled_traffic
from resilience.evaluation.counting import CountingEvaluator
from resilience.evaluation.fast_ecmp import FastEcmpEvaluator
from resilience.rl.policy import load_policy
from resilience.rl.search import gnn_search_attack

SMALL_N = int(os.environ.get("SMALL_N", 40))
SIZES = tuple(int(x) for x in os.environ.get("SIZES", "30,60,100").split(","))
PER_SIZE = int(os.environ.get("PER_SIZE", 5))
KS = (2, 3)
MODEL = os.environ.get("MODEL", "models/attacker_gnn_v3.pt")


def centrality_attack(topo, tm, fm, ev):
    g = nx.Graph()
    for i, (u, v) in enumerate(topo.edges):
        g.add_edge(u, v, idx=i, weight=topo.weight[(u, v)])
    ebc = nx.edge_betweenness_centrality(g, weight="weight")
    top = sorted(ebc, key=ebc.get, reverse=True)[:fm.k]
    return ev.evaluate(topo, tm, Scenario(frozenset(f"l:{g.edges[e]['idx']}" for e in top)))


def run(name, fn, topo, tm, fm):
    ev = CountingEvaluator(FastEcmpEvaluator())
    t = time.perf_counter()
    r = fn(topo, tm, fm, ev)
    return {"method": name, "damage": r.damage, "evals": ev.calls,
            "time": time.perf_counter() - t}


def methods(policy):
    out = [
        ("Glouton", lambda t, tm, fm, ev: greedy_attack(t, tm, fm, ev)),
        ("Centralité", centrality_attack),
        ("GNN v3", lambda t, tm, fm, ev: gnn_search_attack(policy, t, tm, fm, ev)),
    ]
    return out


def bench(lib, policy, exhaustive: bool):
    rows = []
    for topo, tm in lib:
        for k in KS:
            fm = FailureModel(k=k, allowed_kinds=("link",), eval_budget=10**7)
            res = [run(n, f, topo, tm, fm) for n, f in methods(policy)]
            gnn_evals = next(r["evals"] for r in res if r["method"] == "GNN v3")
            res.append(run("Aléatoire", lambda t, x, f, ev: random_attack(
                t, x, FailureModel(f.k, f.allowed_kinds, gnn_evals), ev, n_trials=gnn_evals),
                topo, tm, fm))
            ref = None
            if exhaustive:
                E = len(topo.edges)
                t0 = time.perf_counter()
                ev = FastEcmpEvaluator()
                ref = max(ev.evaluate(topo, tm, Scenario(frozenset(f"l:{i}" for i in c))).damage
                          for c in itertools.combinations(range(E), k))
                res.append({"method": "Exhaustif", "damage": ref, "evals": comb(E, k),
                            "time": time.perf_counter() - t0})
            else:
                ref = next(r["damage"] for r in res if r["method"] == "Glouton")
            for r in res:
                r.update(network=topo.name, nodes=len(topo.nodes), links=len(topo.edges),
                         k=k, ref=ref)
            rows += res
        print(f"  {topo.name} ({len(topo.nodes)} nœuds, {len(topo.edges)} liens) ok", flush=True)
    return rows


def summary(rows, label_ref):
    order = ["Exhaustif", "GNN v3", "Glouton", "Aléatoire", "Centralité"]
    lines = [f"| Méthode | k | Dommage moyen | % de la référence ({label_ref}) | "
             f"Atteint la réf. | Évaluations moy. | Temps moy. (s) |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for k in KS:
        for m in order:
            g = [r for r in rows if r["method"] == m and r["k"] == k]
            if not g:
                continue
            useful = [r for r in g if r["ref"] > 1e-9]
            pct = (sum(r["damage"] / r["ref"] for r in useful) / len(useful)) if useful else 1.0
            hit = sum(r["damage"] >= r["ref"] - 1e-9 for r in g) / len(g)
            lines.append(f"| {m} | {k} | {sum(r['damage'] for r in g) / len(g):.3f} | "
                         f"{pct:.1%} | {hit:.0%} | {sum(r['evals'] for r in g) / len(g):.0f} | "
                         f"{sum(r['time'] for r in g) / len(g):.2f} |")
    return lines


def main():
    torch.set_num_threads(1)
    policy = load_policy(MODEL)
    os.makedirs("results", exist_ok=True)

    print("Partie A — petits réseaux inconnus (optimum exhaustif)", flush=True)
    small = mixed_library(SMALL_N, sizes=(10, 12, 14), seed=90_000)
    rows_a = bench(small, policy, exhaustive=True)

    print("Partie B — passage à l'échelle", flush=True)
    big = []
    for size in SIZES:
        for j in range(PER_SIZE):
            fam = FAMILIES[j % len(FAMILIES)]
            seed = 70_000 + size * 10 + j
            t = family_topology(size, j, f"{fam}{size}-{j}", family=fam, seed=seed)
            big.append((t, scaled_traffic(t, n_demands=2 * size, target_mlu=0.6, seed=seed)))
    rows_b = bench(big, policy, exhaustive=False)

    with open("results/benchmark_attack.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows_a[0]) + ["part"])
        w.writeheader()
        for r in rows_a:
            w.writerow({**r, "part": "A"})
        for r in rows_b:
            w.writerow({**r, "part": "B"})

    md = ["# Benchmark de l'attaquant", "",
          "Évaluateur : Fast ECMP (trafic coupé + trafic perdu par saturation). Réseaux "
          "synthétiques de 5 familles (aléatoire, Waxman, anneau+cordes, Barabási-Albert, "
          "grille), **jamais vus à l'entraînement**. Aléatoire = même nombre d'évaluations "
          "que le GNN.", "",
          f"## A. Écart à l'optimum certifié ({SMALL_N} réseaux de 10 à 14 nœuds)", ""]
    md += summary(rows_a, "optimum")
    md += ["", f"## B. Passage à l'échelle ({', '.join(map(str, SIZES))} nœuds, "
                f"{PER_SIZE} réseaux par taille)", ""]
    md += summary(rows_b, "glouton")
    md += ["", "### Par taille (k=3)", "",
           "| Nœuds | GNN v3 / glouton | Évaluations GNN | Évaluations glouton | Accélération (temps) |",
           "|---:|---:|---:|---:|---:|"]
    for size in SIZES:
        gnn = [r for r in rows_b if r["method"] == "GNN v3" and r["k"] == 3 and r["nodes"] == size]
        gre = [r for r in rows_b if r["method"] == "Glouton" and r["k"] == 3 and r["nodes"] == size]
        if gnn and gre:
            dg, dr = sum(r["damage"] for r in gnn), sum(r["damage"] for r in gre)
            md.append(f"| {size} | {dg / dr if dr else 1:.1%} | "
                      f"{sum(r['evals'] for r in gnn) / len(gnn):.0f} | "
                      f"{sum(r['evals'] for r in gre) / len(gre):.0f} | "
                      f"{sum(r['time'] for r in gre) / max(1e-9, sum(r['time'] for r in gnn)):.1f}x |")
    with open("results/benchmark_attack.md", "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
