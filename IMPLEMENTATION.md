# Plan d'implémentation — Durcissement de la résilience réseau

Guide d'implémentation **modulaire**. Le projet est découpé en **parties**, elles-mêmes en
**sous-parties**. Chaque sous-partie est **autonome** : elle a un objectif unique, des fichiers
précis, ses dépendances explicites, et un **test de validation**. Tu peux en prendre une, la finir,
la cocher, puis passer à la suivante.

---

## Comment lire ce document

Chaque sous-partie suit le même gabarit :

> **X.Y — Titre** · *responsable*
> - **Objectif** : ce que ça permet de faire une fois terminé.
> - **Fichier(s)** : où écrire le code.
> - **Dépend de** : ce qui doit déjà exister (sinon on ne peut pas la faire).
> - **À implémenter** : le contenu attendu.
> - **Validation** : la commande/le test qui prouve que c'est fini.

**Légende dépendances :** `∅` = aucune (faisable tout de suite) · `→` = a besoin de.

### Graphe des dépendances (vue d'ensemble)

```
Partie 0 (socle)
   └─▶ Partie 1 (données)
          └─▶ Partie 2 (évaluation) ──┬─▶ Partie 3 (références)
                                      ├─▶ Partie 4 (vérification exacte)
                                      └─▶ Partie 5 (attaquant RL)
Partie 3 + 5 ──▶ Partie 6 (garde-fous/repli) ──▶ Partie 7 (agent hybride)
Partie 2 + 3 ──▶ Partie 8 (défense) ──▶ boucle attaque/défense
Tout ──▶ Partie 9 (expériences & restitution)
```

### Suivi global

- [ ] **Partie 0** — Socle
- [ ] **Partie 1** — Données
- [ ] **Partie 2** — Évaluation du dommage
- [ ] **Partie 3** — Méthodes de référence
- [ ] **Partie 4** — Vérification exacte
- [ ] **Partie 5** — Attaquant RL
- [ ] **Partie 6** — Garde-fous et repli
- [ ] **Partie 7** — Agent hybride
- [ ] **Partie 8** — Défense
- [ ] **Partie 9** — Expériences et restitution

---

# Partie 0 — Socle (fondations)

### 0.1 — Environnement et dépôt · T1
- **Objectif** : un dépôt installable, Python 3.11, dépendances figées.
- **Fichier(s)** : `pyproject.toml`, `.venv/`, `.gitignore`.
- **Dépend de** : ∅
- **À implémenter** : `pyproject.toml` (deps + extras `dev`) ; venv 3.11 ; `pip install -e ".[dev]"`.
- **Validation** : `python -c "import resilience; print('ok')"`.

### 0.2 — Contrats de données · T1
- **Objectif** : les types immuables échangés entre modules (interface **gelée**).
- **Fichier(s)** : `resilience/contracts.py`.
- **Dépend de** : ∅
- **À implémenter** : `Topology`, `TrafficMatrix`, `FailureModel`, `Scenario`, `DamageResult`,
  `ReinforcementPlan` + `ElementId`/`ElementKind`.
- **Validation** : import OK ; un `Topology(...)` se construit.
- ✅ *Déjà commencé (`Topology`, `TrafficMatrix`).*

### 0.3 — Outillage qualité · T4
- **Objectif** : tests et style automatiques, branche toujours exécutable.
- **Fichier(s)** : `tests/`, `.github/workflows/ci.yml`, config `ruff`/`mypy` (dans `pyproject.toml`).
- **Dépend de** : 0.1
- **À implémenter** : `pytest` qui tourne à vide ; CI lançant `ruff + mypy + pytest`.
- **Validation** : `pytest -q` passe ; CI verte sur une PR.

---

# Partie 1 — Données

### 1.1 — Chargement de topologie · T2
- **Objectif** : lire un réseau (GraphML **ou** CSV utilisateur) → `Topology`.
- **Fichier(s)** : `resilience/data/topology.py`.
- **Dépend de** : 0.2
- **À implémenter** : `load_graphml(path, graph_id, name)`, `load_edgelist(path, graph_id, name)`.
- **Validation** : charger un petit CSV → bons nombres de nœuds/arêtes.

### 1.2 — Chargement / génération du trafic · T2
- **Objectif** : obtenir une `TrafficMatrix` (fichier ou générée).
- **Fichier(s)** : `resilience/data/traffic.py`.
- **Dépend de** : 0.2
- **À implémenter** : `load_traffic(path)` (JSON), `random_traffic(topo, seed)` (gravitaire/uniforme).
- **Validation** : `traffic.total > 0`.

### 1.3 — Construction des SRLG · T2
- **Objectif** : grouper les liens qui tombent ensemble (hypothèse géographique H4).
- **Fichier(s)** : `resilience/data/srlg.py`.
- **Dépend de** : 1.1
- **À implémenter** : `build_geographic_srlg(topo, pos, d)` → `Mapping[int, tuple[int,...]]`.
- **Validation** : deux liens proches finissent dans le même groupe.

### 1.4 — Modèle de défaillance · T5/T8
- **Objectif** : lister les éléments attaquables et valider un scénario.
- **Fichier(s)** : `resilience/failure/scenario.py`, `resilience/failure/model.py`.
- **Dépend de** : 0.2, 1.1
- **À implémenter** : `elements(topo, fm)` (liens/nœuds/SRLG → `"l:i"`, `"n:i"`, `"srlg:i"`),
  `valid(scenario, fm)`.
- **Validation** : `elements` renvoie le bon nombre ; un scénario trop grand est invalide.

---

# Partie 2 — Évaluation du dommage

### 2.1 — Interface et graphe résiduel · T5
- **Objectif** : le socle commun aux évaluateurs + retrait des éléments en panne.
- **Fichier(s)** : `resilience/evaluation/base.py`.
- **Dépend de** : 0.2, 1.4
- **À implémenter** : protocole `Evaluator` ; fonction `residual_graph(topo, scenario)` (retire
  liens/nœuds/SRLG).
- **Validation** : retirer `srlg:i` enlève bien tous ses liens.

### 2.2 — Évaluateur rapide (ECMP) · T5
- **Objectif** : mesurer le dommage vite (majorant) — base de la récompense RL.
- **Fichier(s)** : `resilience/evaluation/fast_ecmp.py`.
- **Dépend de** : 2.1
- **À implémenter** : routage plus courts chemins + ECMP → `DamageResult` (D₁ trafic non acheminé,
  D₂ MLU, D₃ paires déconnectées).
- **Validation** : `damage(scénario vide) == 0` ; le dommage augmente quand on coupe des liens.

### 2.3 — Évaluateur exact (MCF) · T5
- **Objectif** : mesurer le dommage exactement (minorant) — vérification.
- **Fichier(s)** : `resilience/evaluation/exact_mcf.py`, `resilience/solver/backend.py`.
- **Dépend de** : 2.1
- **À implémenter** : flot multi-produits (PL via HiGHS/PuLP) ; backend solveur commutable.
- **Validation** : `exact ≤ rapide` sur plusieurs scénarios (encadrement).

### 2.4 — Cache à budget · T5
- **Objectif** : compter les évaluations et respecter le budget.
- **Fichier(s)** : `resilience/evaluation/cache.py`.
- **Dépend de** : 2.1
- **À implémenter** : `CachedEvaluator` (mémoïsation + `BudgetExceeded`).
- **Validation** : lève l'exception une fois le budget atteint.

### 2.5 — Corrélation rapide/exact · T3
- **Objectif** : prouver que le mode rapide classe les scénarios comme l'exact.
- **Fichier(s)** : `resilience/experiments/metrics.py`.
- **Dépend de** : 2.2, 2.3
- **À implémenter** : `rank_correlation(fast, exact)` (Spearman, Kendall).
- **Validation** : corrélation calculée sur un échantillon.

---

# Partie 3 — Méthodes de référence (attaques classiques)

### 3.1 — Attaque aléatoire · T3
- **Objectif** : la référence basse (tirage au hasard sous budget).
- **Fichier(s)** : `resilience/attack/random.py`.
- **Dépend de** : 1.4, 2.2, 2.4
- **À implémenter** : `RandomAttacker.search(...)` → scénarios triés par dommage.
- **Validation** : ne dépasse jamais le budget ; scénarios valides.

### 3.2 — Attaque gloutonne · T3
- **Objectif** : la **référence forte** à battre (ajout de l'élément de dommage marginal max).
- **Fichier(s)** : `resilience/attack/greedy.py`.
- **Dépend de** : 1.4, 2.2, 2.4
- **À implémenter** : `GreedyAttacker.search(...)`.
- **Validation** : dommage glouton ≥ médiane de l'aléatoire à budget égal.

### 3.3 — Énumération N-1 / N-2 · T3
- **Objectif** : la vérité terrain exhaustive pour k=1 et k=2.
- **Fichier(s)** : `resilience/attack/enumerate.py`.
- **Dépend de** : 1.4, 2.2
- **À implémenter** : `EnumerateAttacker.search(...)` (toutes les combinaisons).
- **Validation** : sur petit réseau, le glouton est proche de l'optimum N-2.

---

# Partie 4 — Vérification exacte

### 4.1 — MILP bi-niveau · T7
- **Objectif** : le vrai pire cas certifié sur petits réseaux (borne de l'attaquant).
- **Fichier(s)** : `resilience/verify/bilevel_milp.py`.
- **Dépend de** : 2.3 (solveur)
- **À implémenter** : MILP `max_z (min_routage dommage)` ; budget `Σz ≤ k` ; écart rapporté.
- **Validation** : résout un réseau ≤ 20–30 liens, k ≤ 5 ; écart ≤ seuil.

### 4.2 — Recherche locale · T7
- **Objectif** : raffiner un scénario (échanges d'éléments) quand le MILP ne passe pas.
- **Fichier(s)** : `resilience/verify/local_search.py`.
- **Dépend de** : 2.2
- **À implémenter** : voisinage « remplacer 1 élément » + montée.
- **Validation** : améliore (ou égale) un scénario donné.

---

# Partie 5 — Attaquant RL

### 5.1 — Environnement (MDP) · T6
- **Objectif** : l'arène où l'agent choisit des pannes et reçoit une récompense.
- **Fichier(s)** : `resilience/rl/env.py`.
- **Dépend de** : 1.4, 2.2, 2.4
- **À implémenter** : `AttackEnv` (Gymnasium) : `reset`, `step` (ajoute 1 élément), récompense =
  dommage marginal, épisode = k pas, `action_masks()`.
- **Validation** : un épisode de k pas se termine ; pas de doublon grâce au masque.

### 5.2 — Observations / features · T6
- **Objectif** : décrire l'état sous forme numérique.
- **Fichier(s)** : `resilience/rl/features.py`.
- **Dépend de** : 1.1
- **À implémenter** : features par élément (degré, capacité, charge, déjà-en-panne) + conversion
  graphe.
- **Validation** : shapes cohérentes, aucun NaN.

### 5.3 — Encodeurs · T6
- **Objectif** : le « cerveau » qui lit le graphe — **MLP d'abord**, GNN ensuite.
- **Fichier(s)** : `resilience/rl/encoders.py`.
- **Dépend de** : 5.2
- **À implémenter** : MLP simple ; puis `GraphEncoder` (GINE/GATv2) interchangeable (ablation).
- **Validation** : forward sans erreur sur une observation.

### 5.4 — Politique MaskablePPO · T6
- **Objectif** : la politique d'action avec masque.
- **Fichier(s)** : `resilience/rl/policy.py`.
- **Dépend de** : 5.1, 5.3
- **À implémenter** : `build_policy(env)` (sb3-contrib MaskablePPO + features extractor).
- **Validation** : s'instancie sans erreur.

### 5.5 — Entraînement (smoke test) · T6
- **Objectif** : vérifier que l'agent apprend (quelques milliers de pas, sans crash).
- **Fichier(s)** : `resilience/rl/train.py`.
- **Dépend de** : 5.4
- **À implémenter** : boucle `model.learn(...)` + sauvegarde + log de la récompense.
- **Validation** : `learn(2000)` tourne ; la récompense moyenne est loggée.

---

# Partie 6 — Garde-fous et repli

### 6.1 — Budgets · T8
- **Objectif** : faire respecter les budgets (pannes, évaluations, renforcement).
- **Fichier(s)** : `resilience/guard/budgets.py`.
- **Dépend de** : 0.2
- **À implémenter** : `enforce(...)`, exception `BudgetExceeded`.
- **Validation** : lève bien au dépassement.

### 6.2 — Réalisme · T8
- **Objectif** : rejeter les scénarios irréalistes (zéro violation).
- **Fichier(s)** : `resilience/guard/realism.py`.
- **Dépend de** : 1.4
- **À implémenter** : `is_realistic(scenario, topo, fm)`.
- **Validation** : 100 % des scénarios produits sont valides.

### 6.3 — Repli · T8
- **Objectif** : garantir « jamais pire que le classique ».
- **Fichier(s)** : `resilience/guard/fallback.py`.
- **Dépend de** : 3.2
- **À implémenter** : `apply_fallback(learned, baseline)` (garde le meilleur à budget égal).
- **Validation** : si appris ≤ baseline → baseline retournée (test unitaire).

---

# Partie 7 — Agent hybride

### 7.1 — Orchestration · T1
- **Objectif** : combiner RL + glouton + repli en une décision.
- **Fichier(s)** : `resilience/agent/hybrid.py`.
- **Dépend de** : 3.2, 5.5, 6.3
- **À implémenter** : `HybridAgent.attack(topo, traffic, fm)` → meilleurs scénarios + flag
  `used_fallback`.
- **Validation** : tourne de bout en bout ; hybride ≥ glouton.

---

# Partie 8 — Défense

### 8.1 — Catalogue d'actions · T7
- **Objectif** : définir les renforcements possibles.
- **Fichier(s)** : `resilience/defend/catalog.py`.
- **Dépend de** : 1.1
- **À implémenter** : `capacity_modules(topo)`, `candidate_links(topo, pos)`.
- **Validation** : renvoie des actions cohérentes avec coûts.

### 8.2 — Défenseur MILP · T7
- **Objectif** : choisir où renforcer sous budget pour minimiser le pire dommage.
- **Fichier(s)** : `resilience/defend/milp_defender.py`.
- **Dépend de** : 2.3, 8.1
- **À implémenter** : MILP min pire dommage sur scénarios critiques, s.c. budget coût.
- **Validation** : produit un `ReinforcementPlan` sous budget.

### 8.3 — Boucle attaque/défense · T7
- **Objectif** : alterner attaque et renforcement, tracer la frontière coût/résilience.
- **Fichier(s)** : `resilience/defend/loop.py`.
- **Dépend de** : 7.1, 8.2
- **À implémenter** : `harden_loop(agent, defender, ..., budgets)`.
- **Validation** : le pire dommage baisse après renforcement ; frontière obtenue.

---

# Partie 9 — Expériences et restitution

### 9.1 — Runner CLI + config YAML · T3
- **Objectif** : tout lancer depuis une configuration.
- **Fichier(s)** : `resilience/experiments/runner.py`, `configs/*.yaml`.
- **Dépend de** : 7.1
- **À implémenter** : `run`, `sweep`, `verify`, `defend` (typer) → écrit en Parquet.
- **Validation** : `runner run configs/exemple.yaml` produit un fichier de résultats.

### 9.2 — Métriques · T3
- **Objectif** : efficacité, écart au pire cas, généralisation.
- **Fichier(s)** : `resilience/experiments/metrics.py`.
- **Dépend de** : 2.5
- **À implémenter** : `efficiency_ratio`, `generalization_gap`, agrégations.
- **Validation** : valeurs cohérentes sur un run.

### 9.3 — Figures · T3
- **Objectif** : courbes dommage/budget et frontière coût/résilience.
- **Fichier(s)** : `resilience/experiments/plots.py`.
- **Dépend de** : 9.1
- **À implémenter** : `plot_cost_resilience`, tableaux méthode × topologie × k.
- **Validation** : un PNG lisible est généré.

### 9.4 — Suivi et reproductibilité · T2/T3
- **Objectif** : lier chaque résultat à sa config, sa graine, son commit.
- **Fichier(s)** : intégration MLflow dans `runner.py`, `docker/environment.lock`.
- **Dépend de** : 9.1
- **À implémenter** : log params/metrics MLflow ; graines fixées (≥ 5) ; env figé.
- **Validation** : `mlflow ui` montre les runs ; relance reproductible.

### 9.5 — Ablations · T6/T3
- **Objectif** : mesurer l'effet de chaque choix (GNN vs MLP, récompense, masque, SRLG…).
- **Fichier(s)** : `configs/ablations/*.yaml`.
- **Dépend de** : 9.1
- **À implémenter** : jeux de configs + `sweep --seeds`.
- **Validation** : tableau comparatif des variantes.

### 9.6 — Options (priorité basse) · T8
- **Objectif** : émulation (Containerlab) et résumé explicable (LLM).
- **Fichier(s)** : `resilience/emulation/containerlab_replay.py`, `resilience/explain/*.py`.
- **Dépend de** : 7.1
- **À implémenter** : rejeu en conteneurs isolés ; vérification des chiffres cités par gabarit.
- **Validation** : perte émulée vs calculée comparées ; 100 % des chiffres vérifiables.

---

## Ordre recommandé (chemin le plus court vers un MVP)

```
0.1 → 0.2 → 1.1 → 1.2 → 1.4 → 2.1 → 2.2 → 2.4 → 3.1 → 3.2
     → 5.1 → 5.2 → 5.3(MLP) → 5.4 → 5.5 → 6.3 → 7.1 → 9.1
```

Le reste (exact MCF, MILP bi-niveau, GNN, défenseur, ablations, options) s'ajoute **après** ce
premier bout-en-bout, chaque sous-partie restant indépendante.
