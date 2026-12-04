# Benchmark du défenseur

12 réseaux inconnus (10–12 nœuds, 5 familles), critère N-2, budget = 3 renforcements (+5 de capacité ou nouveau lien de capacité 5). Juge commun : attaque **exhaustive** en routage optimal (flot exact) après renforcement — le pire dommage est donc certifié, pas estimé.

| Défenseur | Pire dommage N-k (certifié) | Réduction vs aucun | Dommage moyen (k pannes aléatoires) | Meilleur ou égal au meilleur | Temps moy. (s) |
|---|---:|---:|---:|---:|---:|
| Aucun | 0.557 | 0% | 0.096 | 0/12 | 0.0 |
| Aléatoire | 0.469 | 16% | 0.064 | 0/12 | 0.0 |
| Liens chargés | 0.557 | 0% | 0.094 | 0/12 | 0.0 |
| Glouton (v2) | 0.473 | 15% | 0.026 | 0/12 | 1.1 |
| Glouton exact | 0.446 | 20% | 0.019 | 1/12 | 13.2 |
| Robuste (MILP) | 0.122 | 78% | 0.014 | 11/12 | 16.3 |

## Détail par réseau (pire dommage certifié)

| Réseau | Aucun | Aléatoire | Liens chargés | Glouton (v2) | Glouton exact | Robuste (MILP) |
|---|---:|---:|---:|---:|---:|---:|
| barabasi12-126 | 0.277 | 0.277 | 0.277 | 0.277 | 0.277 | 0.083 |
| barabasi12-131 | 0.531 | 0.531 | 0.531 | 0.531 | 0.531 | 0.000 |
| grid10-127 | 0.235 | 0.233 | 0.235 | 0.135 | 0.229 | 0.000 |
| grid10-132 | 0.416 | 0.416 | 0.416 | 0.416 | 0.416 | 0.105 |
| random10-123 | 0.809 | 0.358 | 0.809 | 0.809 | 0.809 | 0.000 |
| random10-133 | 0.615 | 0.533 | 0.615 | 0.369 | 0.369 | 0.219 |
| random12-128 | 0.417 | 0.417 | 0.417 | 0.269 | 0.269 | 0.058 |
| ring10-125 | 0.669 | 0.409 | 0.669 | 0.583 | 0.669 | 0.120 |
| ring12-130 | 0.640 | 0.529 | 0.640 | 0.640 | 0.640 | 0.042 |
| waxman10-129 | 0.605 | 0.585 | 0.605 | 0.421 | 0.316 | 0.184 |
| waxman12-124 | 0.768 | 0.706 | 0.768 | 0.531 | 0.531 | 0.295 |
| waxman12-134 | 0.698 | 0.635 | 0.698 | 0.698 | 0.294 | 0.362 |
