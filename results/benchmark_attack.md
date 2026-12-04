# Benchmark de l'attaquant

Évaluateur : Fast ECMP (trafic coupé + trafic perdu par saturation). Réseaux synthétiques de 5 familles (aléatoire, Waxman, anneau+cordes, Barabási-Albert, grille), **jamais vus à l'entraînement**. Aléatoire = même nombre d'évaluations que le GNN.

## A. Écart à l'optimum certifié (40 réseaux de 10 à 14 nœuds)

| Méthode | k | Dommage moyen | % de la référence (optimum) | Atteint la réf. | Évaluations moy. | Temps moy. (s) |
|---|---:|---:|---:|---:|---:|---:|
| Exhaustif | 2 | 0.474 | 100.0% | 100% | 141 | 0.08 |
| GNN v3 | 2 | 0.469 | 98.7% | 92% | 39 | 0.06 |
| Glouton | 2 | 0.357 | 63.8% | 38% | 34 | 0.02 |
| Aléatoire | 2 | 0.364 | 73.9% | 32% | 30 | 0.02 |
| Centralité | 2 | 0.144 | 19.6% | 0% | 1 | 0.00 |
| Exhaustif | 3 | 0.648 | 100.0% | 100% | 775 | 0.44 |
| GNN v3 | 3 | 0.600 | 92.1% | 65% | 74 | 0.10 |
| Glouton | 3 | 0.504 | 74.5% | 32% | 49 | 0.03 |
| Aléatoire | 3 | 0.499 | 74.6% | 20% | 69 | 0.03 |
| Centralité | 3 | 0.197 | 24.2% | 0% | 1 | 0.00 |

## B. Passage à l'échelle (30, 60, 100 nœuds, 5 réseaux par taille)

| Méthode | k | Dommage moyen | % de la référence (glouton) | Atteint la réf. | Évaluations moy. | Temps moy. (s) |
|---|---:|---:|---:|---:|---:|---:|
| GNN v3 | 2 | 0.062 | 1132.6% | 87% | 42 | 0.85 |
| Glouton | 2 | 0.037 | 100.0% | 100% | 371 | 10.71 |
| Aléatoire | 2 | 0.041 | 641.0% | 60% | 42 | 0.49 |
| Centralité | 2 | 0.000 | 0.0% | 40% | 1 | 0.04 |
| GNN v3 | 3 | 0.097 | 125.4% | 73% | 79 | 1.38 |
| Glouton | 3 | 0.073 | 100.0% | 100% | 555 | 17.03 |
| Aléatoire | 3 | 0.059 | 105.0% | 53% | 79 | 0.89 |
| Centralité | 3 | 0.000 | 0.0% | 13% | 1 | 0.03 |

### Par taille (k=3)

| Nœuds | GNN v3 / glouton | Évaluations GNN | Évaluations glouton | Accélération (temps) |
|---:|---:|---:|---:|---:|
| 30 | 143.4% | 80 | 159 | 1.2x |
| 60 | 97.6% | 78 | 437 | 5.0x |
| 100 | 164.7% | 78 | 1070 | 18.4x |
