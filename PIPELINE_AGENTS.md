# Pipeline des agents

1. **Évaluateur Fast ECMP** : route le trafic sur les plus courts chemins (ECMP, un Dijkstra par source) et compte comme dommage le trafic **coupé** *et* le trafic **perdu par saturation** (chaque chemin est limité par son lien le plus chargé). C'est un majorant du dommage exact : `déconnexion seule ≤ exact (LP) ≤ Fast ECMP`. L'évaluateur exact (programmation linéaire, HiGHS) reste disponible pour la vérification.
2. **Attaquant GNN v3** (`resilience/rl/policy.py`) : lit la topologie, le trafic et la **charge actuelle de chaque lien** (utilisation, part du trafic, saturation) ; ses couches GINEConv propagent ces informations de lien ; il attribue un score à chaque lien.
3. **Recherche guidée** (`resilience/rl/search.py`) :
   - *faisceau* : garde les 4 meilleurs ensembles partiels ; chacun ne s'étend que vers les 8 liens les mieux classés par le GNN ;
   - *recherche locale* : remplace un lien du meilleur scénario par un lien proposé par le GNN tant que le dommage augmente (corrige les pièges du glouton : deux liens inoffensifs séparément mais mortels ensemble).
   Chaque évaluation est mise en cache et comptée.
4. **Défenseur glouton** : teste les renforcements possibles (capacité supplémentaire ou nouveau lien) et, pour chaque réseau candidat, relance l'attaque GNN guidée ; il garde le renforcement qui réduit le plus le dommage, jusqu'au budget donné.

## Entraînement (`python -m scripts.train_gnn`)

Imitation de l'**optimum certifié** : sur ~400 petits réseaux variés (5 familles : aléatoire, Waxman, anneau+cordes, Barabási-Albert, grille ; trafic dimensionné pour une MLU initiale de 40 à 85 %), tous les scénarios de k = 2 et 3 pannes sont énumérés. Le GNN apprend la valeur optimale de chaque lien. Le modèle est sélectionné sur des réseaux **plus grands et jamais vus** (16 à 24 nœuds), puis sauvegardé dans `models/attacker_gnn_v3.pt`.

## Mesure (`python -m scripts.benchmark_attack`)

Écart à l'optimum exhaustif sur des réseaux inconnus, puis passage à l'échelle (30 à 100 nœuds) face au glouton, à l'aléatoire (même nombre d'évaluations) et à une heuristique structurelle (centralité). Résultats dans `results/benchmark_attack.md`.

## Limites

La recherche guidée ne certifie pas le pire scénario global : elle ne teste que les liens proposés par le GNN. Les pannes de nœuds et de SRLG passent par les méthodes Greedy/Random (la voie GNN ne gère que les liens).
