# Ablation de l'attaquant

| Variante | k | % de l'optimum | Optimum atteint | Évaluations |
|---|---:|---:|---:|---:|
| A0 Glouton, ancien évaluateur | 2 | 63.8% | 38% | 0 |
| A0 Glouton, ancien évaluateur | 3 | 73.2% | 32% | 0 |
| A1 GNN non entraîné + recherche | 2 | 70.7% | 38% | 39 |
| A1 GNN non entraîné + recherche | 3 | 70.1% | 28% | 77 |
| A2 GNN PPO + recherche | 2 | 97.1% | 90% | 38 |
| A2 GNN PPO + recherche | 3 | 87.9% | 52% | 74 |
| A3 GNN v3 + guidé v2 (faisceau 1) | 2 | 73.5% | 48% | 17 |
| A3 GNN v3 + guidé v2 (faisceau 1) | 3 | 81.9% | 38% | 25 |
| A4 GNN v3 + faisceau 4 | 2 | 98.1% | 90% | 36 |
| A4 GNN v3 + faisceau 4 | 3 | 92.1% | 65% | 66 |
| A5 GNN v3 + faisceau 4 + échanges | 2 | 98.7% | 92% | 39 |
| A5 GNN v3 + faisceau 4 + échanges | 3 | 92.1% | 65% | 74 |

Évaluateurs (200 scénarios k=2) : violations de l'encadrement = 0, saturation déterminante = 175/200, écart moyen Fast-Exact = 0.0759
Temps d'entraînement PPO : 19 s
