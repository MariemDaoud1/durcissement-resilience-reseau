<div align="center">

# Résilience Réseau — Agent hybride de durcissement

**Attaquant RL · Vérificateur exact · Défenseur MILP**

*Projet 15 — Ingénieurs 4ᵉ année, filière réseaux*

![Python](https://img.shields.io/badge/python-3.11-blue)
![Status](https://img.shields.io/badge/statut-en%20d%C3%A9veloppement-orange)
![License](https://img.shields.io/badge/licence-acad%C3%A9mique-lightgrey)

Un **laboratoire de simulation** qui trouve les combinaisons de **k pannes simultanées** les plus
dommageables pour un réseau, mesure l'écart au vrai pire cas, puis **renforce** le réseau sous budget.

</div>

---

## Table des matières

**Comprendre la solution**
1. [Le problème](#1-le-problème)
2. [Notre solution en bref](#2-notre-solution-en-bref)
3. [Ce que le système est (et n'est pas)](#3-ce-que-le-système-est-et-nest-pas)
4. [L'agent hybride : l'orchestrateur](#4-lagent-hybride--lorchestrateur)
5. [Qui propose, qui valide](#5-qui-propose-qui-valide)
6. [Cycle d'exécution et stockage](#6-cycle-dexécution-et-stockage)
7. [La boucle attaque / défense](#7-la-boucle-attaque--défense)

**Référence technique**
8. [Architecture et modules](#8-architecture-et-modules)
9. [Formulation du problème](#9-formulation-du-problème)
10. [Installation](#10-installation)
11. [Démarrage rapide](#11-démarrage-rapide)
12. [Préparation des données](#12-préparation-des-données)
13. [Référence de configuration](#13-référence-de-configuration)
14. [Interface en ligne de commande](#14-interface-en-ligne-de-commande)
15. [Structure du dépôt](#15-structure-du-dépôt)
16. [Contrats de données](#16-contrats-de-données)
17. [Workflow de développement](#17-workflow-de-développement)
18. [Tests et qualité](#18-tests-et-qualité)
19. [Résultats attendus](#19-résultats-attendus)
20. [Feuille de route](#20-feuille-de-route)
21. [Organisation de l'équipe](#21-organisation-de-léquipe)
22. [Dépannage (FAQ)](#22-dépannage-faq)
23. [Glossaire](#23-glossaire)
24. [Licence et références](#24-licence-et-références)

---

# Comprendre la solution

## 1. Le problème

Quand un opérateur vérifie la robustesse de son réseau, il teste en général la survie à **une
seule panne de lien** : le critère **N-1**. Mais ce n'est pas ainsi que surviennent les grosses
pannes. Les incidents graves viennent de pannes **simultanées** :

- une tranchée coupe d'un coup plusieurs liens partageant le même conduit (**SRLG**) ;
- un routeur entier s'arrête (panne de **nœud**) ;
- le trafic rerouté **sature** à son tour d'autres liens.

On voudrait donc tester la survie à **k pannes simultanées** (critère **N-k**). Problème :
le nombre de cas explose.

| Réseau | k = 2 | k = 3 | k = 5 |
|---|---|---|---|
| 50 liens | 1 225 | 19 600 | 2 118 760 |

Chaque cas exige de recalculer le routage **et** la charge de tous les liens : l'énumération
devient impraticable. **Il faut apprendre à cibler** les pannes qui font le plus mal, au lieu de
toutes les essayer.

---

## 2. Notre solution en bref

Nous construisons un **agent hybride** : un système qui, à partir d'un modèle de réseau,
(1) **cherche** les pires combinaisons de pannes, (2) **mesure et certifie** leur gravité, puis
(3) **propose des renforcements** sous budget.

« Hybride » parce qu'il **combine plusieurs familles de méthodes** au lieu d'en miser une seule :

- 🔍 un **attaquant appris** (RL) qui repère vite les éléments critiques ;
- 📏 un **évaluateur** qui mesure le dommage d'un scénario ;
- ✅ un **vérificateur exact** (MILP) qui calcule le vrai pire cas sur les petits réseaux ;
- 🛡️ un **défenseur** (MILP) qui choisit où ajouter de la capacité ;
- 🚧 des **garde-fous** qui écartent les scénarios irréalistes et **replient** sur une méthode
  classique si l'attaquant appris n'est pas meilleur.

> **Garantie centrale.** Grâce au repli, l'agent hybride **ne peut jamais faire pire** qu'une
> méthode classique à budget égal : l'apprentissage ne peut qu'apporter un gain, jamais une perte.

---

## 3. Ce que le système est (et n'est pas)

C'est le point qui prête le plus à confusion, à cause du mot « attaque ».

> ⚠️ **« Attaque » ≠ cyberattaque.** Ici, une *attaque* est une **combinaison de pannes
> simultanées simulée** sur un modèle du réseau. L'*attaquant* est un **algorithme de recherche**,
> pas un intrus. Personne n'attaque réellement le réseau.

| Le système **n'est pas…** | Le système **est…** |
|---|---|
| un outil de surveillance **temps réel** | un outil d'**analyse hors-ligne** (en labo) |
| en attente d'un événement extérieur | **lancé par l'utilisateur**, il tourne puis s'arrête |
| réactif à de vraies intrusions | générateur de **scénarios hypothétiques** (« et si ces 3 liens tombaient ? ») |
| branché sur le réseau de production | branché sur un **modèle** (topologie + matrice de trafic) |

**L'image juste :** un **banc de stress-test**, comme un crash-test en soufflerie — pas un
système de défense en direct.

---

## 4. L'agent hybride : l'orchestrateur

L'« agent hybride » **n'est pas un module de plus** à côté du RL et du MILP. C'est le **tout qui
les contient et les coordonne** — le chef d'orchestre.

> Comme une **voiture hybride** : un seul véhicule, deux moteurs qui se relaient (thermique +
> électrique). Ici : un seul agent, plusieurs « moteurs » (appris, exact, heuristique, règles).

```
┌─────────────────────── AGENT HYBRIDE (agent/hybrid.py) ───────────────────────┐
│                                                                                │
│   entrée : réseau + trafic + budget                                            │
│                                                                                │
│   1. lance l'attaquant RL        ─┐                                            │
│   2. lance le glouton (baseline) ─┤→ REPLI : garde le meilleur à budget égal   │
│   3. évalue les scénarios (rapide / exact)                                      │
│   4. (petits réseaux) VÉRIFIE avec le MILP bi-niveau → écart au pire cas       │
│   5. passe les pires scénarios au DÉFENSEUR MILP → plan de renforcement         │
│   6. ré-attaque le réseau renforcé                                             │
│                                                                                │
│   sortie : pires scénarios + plan de renforcement + garantie « jamais pire »   │
└────────────────────────────────────────────────────────────────────────────────┘
```

Tout ce qui est dans la boîte **= l'agent hybride**. Le RL, le MILP, le repli sont ses **organes
internes**. La « boucle » entre l'attaquant et le vérificateur se déroule **à l'intérieur** de lui.

| Terme | De quoi on parle |
|---|---|
| **Agent hybride** | le **système global** (1), l'orchestrateur qui combine tout |
| **Agent RL** | **un composant** interne — le **seul** qui *apprend* |
| MILP (vérificateur + défenseur) | des composants internes — optimiseurs exacts, pas des agents |

> **Rôles asymétriques, jamais simultanés.** L'attaquant (qui *apprend*) et le défenseur (qui
> *optimise*) ne s'entraînent jamais en même temps : ils **alternent**. On évite ainsi
> l'instabilité des systèmes à deux apprenants compétitifs (laissée en extension optionnelle).

---

## 5. Qui propose, qui valide

Principe directeur : **on ne fait jamais confiance à un module appris sur parole.** Les modules
*appris ou approchés* **proposent** vite ; les modules *exacts ou à base de règles* **valident** —
chacun contre une **référence** et avec un **critère chiffré**.

| Validateur | Valide… | Contre quelle référence | Critère |
|---|---|---|---|
| Évaluateur **exact** | l'évaluateur rapide | optimum de flot multi-produits (PL) | encadrement `exact ≤ rapide` + corrélation de rang |
| Vérificateur **MILP** | l'attaquant | vrai pire cas (bi-niveau) | **écart à l'optimum** certifié |
| **Garde-fous** | le réalisme des scénarios | le modèle de défaillance | **0 violation** (budget, SRLG) |
| **Repli** | l'apprentissage | la baseline classique | **≥ glouton** à budget égal |

C'est ce qui permet à l'hybride de **ne pas cumuler les défauts** de ses composants : chaque
proposition apprise est soit confrontée à un **calcul exact**, soit à une **règle**, soit à une
**référence classique**.

---

## 6. Cycle d'exécution et stockage

Le système fonctionne par **campagnes** : tu lances une commande, elle tourne jusqu'au bout,
écrit ses résultats, puis s'arrête. Rien ne tourne en continu.

```
Tu lances : runner run config.yaml
   │
   ▼
1. Charge le réseau + le trafic (un modèle)
2. L'attaquant PROPOSE un scénario de pannes   ──┐
3. L'évaluateur MESURE son dommage              │  boucle interne,
4. L'attaquant ajuste, propose le suivant       │  jusqu'à épuisement du
   …                                             │  budget d'évaluations
   ─────────────────────────────────────────────┘
5. Garde les PIRES scénarios trouvés
6. ÉCRIT les résultats (Parquet + MLflow)
7. S'arrête
```

**On stocke, et on revient.** Les scénarios trouvés et leur dommage sont **persistés** :

- **Parquet** — un fichier de résultats (scénario, dommage, méthode, graine, commit…) ;
- **MLflow** — un journal consultable (`mlflow ui`) pour comparer les runs.

On y **revient** ensuite pour : comparer les méthodes, inspecter/rejouer un scénario précis, et
surtout **nourrir le défenseur** avec les scénarios critiques stockés.

---

## 7. La boucle attaque / défense

Le durcissement est une **suite d'exécutions successives** (pas du temps réel), chacune lisant les
résultats stockés de la précédente :

```
Exécution 1 : attaque le réseau         → stocke les pires scénarios
Exécution 2 : défenseur renforce        → à partir de ces scénarios stockés
Exécution 3 : ré-attaque le réseau renforcé → le pire dommage a-t-il baissé ?
     … on recommence en faisant varier le budget
         → on trace la frontière coût / résilience
```

```
   ┌──────────────┐     scénarios critiques      ┌──────────────┐
   │  Attaquant   │ ───────────────────────────▶ │  Défenseur   │
   │ (RL/glouton) │                               │   (MILP)     │
   └──────▲───────┘                               └──────┬───────┘
          │           réseau renforcé (capacité,         │
          └──────────── chemins de secours) ◀────────────┘
```

---

# Référence technique

## 8. Architecture et modules

### 8.1 Les cinq modules

| Module | Technique | Rôle |
|---|---|---|
| **Recherche** | Attaquant RL à représentation par graphe (GNN ou MLP en comparaison) | Propose, pas à pas, un ensemble d'éléments à faire tomber dans la limite de k |
| **Évaluation** | Routage après panne + flot multi-produits | Mesure le dommage (trafic non acheminé, MLU, paires déconnectées) et fournit la récompense |
| **Vérification** | MILP bi-niveau (petits réseaux) + contrôles de graphe | Borne la qualité des scénarios, confirme le dommage par l'évaluation exacte, affine (recherche locale) |
| **Décision** | Défenseur MILP de renforcement | Choisit extensions de capacité et chemins de secours sous budget, à partir des scénarios critiques |
| **Garde-fou** | Budgets, SRLG, **repli** | Interdit les scénarios irréalistes et les renforcements hors budget ; repli sur glouton/aléatoire si le RL n'est pas meilleur |

*(Module optionnel : **Explication** — résumé en langage naturel d'un scénario critique, avec vérification des chiffres par gabarit.)*

### 8.2 Flux de données à l'exécution

```
                         configs/*.yaml
                              │
                              ▼
┌──────────┐   Topology   ┌──────────┐  éléments   ┌──────────┐
│   data   │─────────────▶│ failure  │────────────▶│  attack  │
│ topo/    │  Traffic     │ budget k │  attaquables│ aléatoire│
│ traffic/ │              │ SRLG     │             │ glouton  │
│ srlg     │              └──────────┘             │ RL       │
└──────────┘                                       └────┬─────┘
                                                        │ scénarios proposés
                                                        ▼
                               ┌──────────────────────────────────┐
                               │            evaluation            │
                               │  rapide (ECMP) → majorant        │
                               │  exact  (MCF)  → minorant        │
                               └────────────────┬─────────────────┘
                                                │ dommage
                                                ▼
                        ┌──────────┐  repli   ┌──────────┐   meilleur
                        │  guard   │─────────▶│  agent   │──────────▶ Parquet + figures
                        │ budgets  │          │ hybride  │           (+ MLflow)
                        │ realism  │          └──────────┘
                        │ fallback │
                        └──────────┘
```

---

## 9. Formulation du problème

### 9.1 Dommage d'un scénario

Un **scénario** est un ensemble d'éléments (liens, nœuds, SRLG) simultanément en panne, de
cardinal au plus **k**. Après retrait de ces éléments, on route le trafic et on mesure :

- **D₁ — trafic non acheminé** (métrique principale) : `(demande totale − demande routée) / demande totale ∈ [0, 1]` ;
- **D₂ — MLU** (*Maximum Link Utilization*) : `max_e charge(e) / capacité(e)` ;
- **D₃ — paires déconnectées** : nombre de couples origine-destination sans chemin.

### 9.2 Deux évaluateurs, un encadrement

| Mode | Méthode | Propriété | Usage |
|---|---|---|---|
| **Rapide** | Plus courts chemins + ECMP | **Majorant** du dommage | Entraînement RL (récompense) |
| **Exact** | Flot multi-produits (PL) | **Minorant** du dommage | Vérification |

Le vrai dommage est toujours **encadré** : `dommage_exact ≤ dommage_réel ≤ dommage_rapide`. On
mesure aussi la **corrélation de rang** (Spearman, Kendall) entre les deux modes.

### 9.3 Attaquant comme MDP

L'attaquant est un **processus de décision markovien** :

- **État** : graphe + éléments déjà en panne + charges courantes ;
- **Action** : ajouter un élément au scénario (actions invalides **masquées**) ;
- **Récompense** : dommage **marginal** apporté par l'élément (récompense dense R1) ;
- **Épisode** : k pas (le budget de pannes).

Algorithme : **MaskablePPO** (PPO à masque d'actions), encodeur **GNN** (GINE/GATv2) comparé à un
**MLP**.

### 9.4 Défenseur (MILP)

Le défenseur minimise le **pire dommage** sur un ensemble de scénarios critiques, sous un budget
de coût : il choisit des **modules de capacité** à ajouter et des **liens de secours** à activer.
La boucle attaque/défense trace la **frontière coût/résilience**.

---

## 10. Installation

### 10.1 Depuis les sources

```bash
git clone <url> resilience-reseau
cd resilience-reseau
python3.11 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

### 10.2 Avec Docker (environnement reproductible)

```bash
docker build -t resilience -f docker/Dockerfile .
docker run --rm -v "$PWD":/app resilience run configs/exemple.yaml
```

### 10.3 Dépendances

| Domaine | Paquets |
|---|---|
| Graphes | NetworkX |
| Calcul | NumPy, pandas, PyArrow |
| PL / MILP | HiGHS (`highspy` / PuLP) · *Gurobi si licence académique* |
| RL | PyTorch, PyTorch Geometric, `sb3-contrib` (MaskablePPO) |
| Suivi | MLflow |
| Qualité | pytest, mypy, ruff |

**Contraintes cibles :** Linux x86-64, Python 3.11, exécution possible **sans GPU**.

---

## 11. Démarrage rapide

```bash
# 1. Récupérer une topologie et une matrice de trafic (voir §12), les placer dans data_assets/
# 2. Lancer une campagne
python -m resilience.experiments.runner run configs/exemple.yaml

# 3. Inspecter les résultats
python -m resilience.experiments.plots results/nsfnet_k3.parquet
mlflow ui   # tableau de bord de suivi, http://localhost:5000
```

---

## 12. Préparation des données

| Donnée | Source | Format d'origine | Format interne |
|---|---|---|---|
| **Topologies** | [Internet Topology Zoo](http://www.topology-zoo.org) | GraphML | `Topology` |
| **Matrices de trafic** | [SNDlib](http://sndlib.put.poznan.pl) — Abilene, GÉANT | XML/natif | JSON `{(s,t): d_st}` |
| **SRLG** | générés | — | groupes d'arêtes |
| **Scénarios de panne** | générés | — | `Scenario` |

```bash
mkdir -p data_assets
cp ~/Downloads/Nsfnet.graphml     data_assets/nsfnet.graphml
cp ~/Downloads/abilene_traffic.*  data_assets/
```

> Les **SRLG** sont construits selon l'hypothèse **géographique (H4)** : les liens aux tracés
> proches (paramètre `d`) partagent un risque. Toute hypothèse est **justifiée et citée** (`docs/`).

---

## 13. Référence de configuration

```yaml
# configs/exemple.yaml
experiment: baseline            # nom de l'expérience MLflow
graph_id:   nsfnet              # identifiant lisible de la topologie
topology:   data_assets/nsfnet.graphml
traffic:    data_assets/nsfnet_tm.json

k:            3                 # cardinal max du scénario de panne (N-k)
kinds:        [link, node, srlg]# types d'éléments attaquables
eval_budget:  2000             # nb max d'appels à l'évaluateur

attacker:     hybrid            # random | greedy | enumerate | rl | hybrid
evaluator:    fast              # fast | exact
seed:         0                 # graine (reproductibilité)
out:          results/nsfnet_k3.parquet
```

| Clé | Type | Description |
|---|---|---|
| `k` | entier | Taille maximale du scénario (critère N-k) |
| `kinds` | liste | Éléments autorisés : `link`, `node`, `srlg` |
| `eval_budget` | entier | Budget d'évaluations (unité de comparaison entre méthodes) |
| `attacker` | enum | Méthode de recherche du pire cas |
| `evaluator` | enum | Mode d'évaluation du dommage |
| `seed` | entier | Graine aléatoire ; ≥ 5 graines pour les campagnes |

---

## 14. Interface en ligne de commande

```bash
python -m resilience.experiments.runner <commande> [options]
```

| Commande | Effet |
|---|---|
| `run <config.yaml>` | Exécute une campagne et écrit les résultats (Parquet + MLflow) |
| `sweep <dir> --seeds N` | Balaie toutes les configs d'un dossier sur N graines (ablations) |
| `verify <config.yaml>` | Calcule la borne exacte (MILP bi-niveau) sur un petit réseau |
| `defend <config.yaml>` | Lance la boucle attaque/renforcement et trace la frontière coût/résilience |

---

## 15. Structure du dépôt

```
resilience/
  contracts.py   # types immuables échangés entre modules (interface GELÉE en S2)
  data/          topology.py  traffic.py  srlg.py          # T2
  failure/       model.py     scenario.py                   # T5, T8
  evaluation/    base.py  fast_ecmp.py  exact_mcf.py  cache.py   # T5
  attack/        base.py  random.py  greedy.py  enumerate.py     # T3
  rl/            env.py  encoders.py  policy.py  train.py        # T6
  verify/        bilevel_milp.py  local_search.py              # T7
  defend/        catalog.py  milp_defender.py  loop.py          # T7
  guard/         budgets.py  realism.py  fallback.py            # T8
  agent/         hybrid.py                                      # T1
  solver/        backend.py        (HiGHS | Gurobi)             # T7
  experiments/   runner.py  metrics.py  plots.py               # T3
  explain/       llm_summary.py  template_check.py  (option)   # T8
  emulation/     containerlab_replay.py            (option)    # T8
configs/         *.yaml  (topologies, k, budgets, ablations)
tests/           unit/  contract/  integration/
docker/          Dockerfile  environment.lock
docs/            documentation, rapport, références
data_assets/     topologies et matrices de trafic (non versionnées)
results/         sorties Parquet (non versionnées)
```

### Rôle de chaque module

| Dossier | Responsabilité | Fichiers clés |
|---|---|---|
| `data/` | Charger topologies (GraphML) et trafic, construire les SRLG | `topology.py`, `traffic.py`, `srlg.py` |
| `failure/` | Modèle de défaillance : éléments autorisés, budget k, validité | `model.py`, `scenario.py` |
| `evaluation/` | Mesurer le dommage (rapide/exact) + cache à budget | `fast_ecmp.py`, `exact_mcf.py`, `cache.py` |
| `attack/` | Références de recherche du pire cas | `random.py`, `greedy.py`, `enumerate.py` |
| `rl/` | Environnement, encodeurs graphe, politique, entraînement | `env.py`, `encoders.py`, `policy.py`, `train.py` |
| `verify/` | Borne exacte (MILP bi-niveau) et raffinement | `bilevel_milp.py`, `local_search.py` |
| `defend/` | Catalogue d'actions, défenseur MILP, boucle | `milp_defender.py`, `loop.py` |
| `guard/` | Budgets, réalisme, **repli** | `budgets.py`, `realism.py`, `fallback.py` |
| `agent/` | Orchestration de l'agent hybride | `hybrid.py` |
| `solver/` | Abstraction du solveur PL/MILP | `backend.py` |
| `experiments/` | Campagnes, métriques, figures | `runner.py`, `metrics.py`, `plots.py` |

---

## 16. Contrats de données

Les modules s'échangent des **objets Python immuables et typés** (dataclasses `frozen`). Cette
interface est **gelée en semaine 2** et ne peut évoluer que par demande de fusion approuvée. Elle
permet de tester chaque module seul et de remplacer une implémentation sans toucher aux autres.

| Type | Contenu |
|---|---|
| `Topology` | nœuds, arêtes, capacités, poids, SRLG |
| `TrafficMatrix` | demandes `d_st` par paire origine-destination |
| `FailureModel` | budget `k`, types autorisés, budget d'évaluations |
| `Scenario` | ensemble gelé d'éléments en panne |
| `DamageResult` | dommage (D₁, D₂, D₃), mode, faisabilité, métadonnées |
| `ReinforcementPlan` | capacités ajoutées, liens créés, coût |

> **Point de coordination critique (cahier des charges).** Le format du **scénario** et le format
> de la **réponse de l'évaluateur** sont figés en S2, avec des **tests de contrat** entre
> attaquant, évaluateur, vérificateur et défenseur.

---

## 17. Workflow de développement

On construit dans l'ordre du flux de données — chaque brique a besoin de la précédente pour être
testée :

```
contracts → data → evaluation(rapide) → attack(aléatoire+glouton) → rl(env) → guard(repli) → agent → runner
```

**Cycle par module** (à répéter partout) :

1. Écrire la **signature** conforme à `contracts.py`.
2. Écrire un **test minimal** d'abord (ex. `damage(∅) == 0`).
3. Implémenter jusqu'à ce que le test passe.
4. **Commit** — toujours garder un état qui tourne.
5. Passer au module suivant.

**Règles d'équipe :** un module = un responsable + un relecteur · une synchro/semaine avec démo de
l'intégré · toute modification d'un contrat passe par une fusion approuvée · la branche principale
reste **toujours exécutable** (la CI bloque les fusions rouges).

---

## 18. Tests et qualité

```bash
pytest -q                          # unit/ + contract/ + integration/
pytest --cov=resilience            # avec couverture
ruff check . && mypy resilience    # style + typage strict
```

| Niveau | Vérifie | Dossier |
|---|---|---|
| **Unitaire** | Chaque fonction/classe isolée | `tests/unit/` |
| **Contrat** | Les types d'E/S entre modules | `tests/contract/` |
| **Intégration** | Le pipeline de bout en bout | `tests/integration/` |

Cibles : code **typé**, **documenté**, **formaté** ; **aucun arrêt non contrôlé** (PL infaisable
et temps limite gérés) ; **100 %** des scénarios produits respectent le modèle de défaillance.

---

## 19. Résultats attendus

- 📈 **Courbe du pire dommage** trouvé selon le budget d'évaluations, par méthode (aléatoire,
  glouton, N-k tronqué, RL, hybride), avec **intervalles de confiance** sur plusieurs graines.
- 📐 **Écart au pire cas exact** (en % du dommage optimal) par méthode, topologie et budget k.
- 🔗 **Corrélation** entre évaluateur rapide et exact.
- 🌍 **Généralisation** sur topologies, trafics et budgets **non vus**.
- 💰 **Frontière coût/résilience** : pire dommage avant/après renforcement, et coût.
- 🧪 **Ablation à trois bras** : IA seule / classique seule / hybride ; + surcoût des modules de
  vérification et de garde-fou.

---

## 20. Feuille de route

| Phase | Semaines | Contenu | Jalon |
|---|---|---|---|
| Fondations | S1–2 | Données, modèle de défaillance, évaluateur, références, MILP exact | **Gel des contrats** |
| Attaquant | S3–4 | Environnement RL, attaquant, intégration | **Version bout-en-bout** |
| Défense | S5–6 | Généralisation, garde-fous, défenseur MILP, boucle | **Gel du code** |
| Résultats | S7 | Campagnes finales, ablations, émulation (option) | — |
| Restitution | S8 | Rapport (8–10 p.) et soutenance | **Soutenance** |

- [x] Livrable 1 — analyse des besoins et conception
- [ ] S1–2 · [ ] S3–4 · [ ] S5–6 · [ ] S7 · [ ] S8

---

## 21. Organisation de l'équipe

| Rôle | Périmètre | Livrable |
|---|---|---|
| **T1** Chef de projet, intégrateur | `agent/`, CI, Docker | Agent intégré |
| **T2** Banc d'essai, données | `data/`, `docker/` | Dépôt exécutable |
| **T3** Évaluation, statistiques | `attack/`, `experiments/` | Tableaux et figures |
| **T4** Rédaction, documentation | `docs/` | Rapport 8–10 pages |
| **T5** Évaluateur de dommage | `evaluation/`, `failure/` | Évaluateur testé |
| **T6** Attaquant RL | `rl/` | Politique entraînée |
| **T7** Borne exacte, défenseur | `verify/`, `defend/`, `solver/` | Borne et défenseur |
| **T8** Garde-fous, validation | `guard/`, `explain/`, `emulation/` | Garde-fous testés |

*Groupe de 7 : T3+T4 fusionnent. Groupe de 6 : T3+T4 et T5+T7 fusionnent.*

---

## 22. Dépannage (FAQ)

**Le système surveille-t-il le réseau en temps réel ?**
Non. C'est un outil d'analyse **hors-ligne** : tu lances une campagne, elle tourne sur un *modèle*
du réseau, puis s'arrête. Voir [§3](#3-ce-que-le-système-est-et-nest-pas).

**L'« agent hybride », c'est un module de plus ?**
Non : c'est l'**orchestrateur** qui contient et coordonne tous les autres. Voir
[§4](#4-lagent-hybride--lorchestrateur).

**L'évaluateur rapide est trop lent (> 20 ms/scénario).**
Vectoriser avec NumPy, activer le cache (`CachedEvaluator`), réduire la taille du réseau de test,
profiler tôt.

**Le MILP bi-niveau ne termine pas.**
Le limiter à ≤ 30 liens et k ≤ 5, fixer un temps limite et **rapporter l'écart** ; utiliser la
recherche locale comme repli.

**L'attaquant RL ne bat pas le glouton.**
Ce n'est pas un échec : le **repli** garantit un résultat au moins aussi bon. Essayer récompense
dense, curriculum sur k, masque d'actions ; documenter le cas comme résultat scientifique.

**Pas de licence Gurobi / pas de GPU.**
HiGHS (libre) par défaut ; tout tourne sur CPU, quitte à réduire le nombre de pas d'entraînement.

---

## 23. Glossaire

| Terme | Définition |
|---|---|
| **N-1, N-k** | Survie du réseau à 1 (resp. k) pannes simultanées |
| **SRLG** | *Shared Risk Link Group* — liens partageant une ressource physique, tombant ensemble |
| **Scénario** | Ensemble d'éléments en panne, de cardinal ≤ k |
| **ECMP** | *Equal-Cost Multi-Path* — répartition à parts égales entre plus courts chemins |
| **MCF** | *Multi-Commodity Flow* — flot multi-produits (PL) |
| **MLU** | *Maximum Link Utilization* — charge max sur capacité |
| **MILP** | Programme linéaire en nombres entiers mixte |
| **Bi-niveau** | Optimisation dont une contrainte est elle-même une optimisation |
| **PPO** | *Proximal Policy Optimization* — algorithme de RL |
| **GNN / MLP** | Réseau de neurones sur graphe / perceptron multicouche |
| **Repli** | Bascule automatique vers une méthode classique si le RL n'est pas meilleur |
| **Campagne** | Une exécution complète, lancée par l'utilisateur, qui produit des résultats stockés |

---

## 24. Licence et références

Dépendances **libres** ; le solveur commercial (Gurobi) n'est utilisé que sous **licence
académique** et n'est **jamais** inclus dans le dépôt (clés et licences hors versionnement).

**Références de base :** Wood 1993 (*Network Interdiction*) · Smith & Lim 2008 · Colson et al.
2007 (*Bilevel Optimization*) · Bienstock & Verma 2010 (*N-k Problem*) · Pinto et al. 2017
(*Robust Adversarial RL*) · Schulman et al. 2017 (*PPO*) · Dai et al. 2017 (*Learning
Combinatorial Optimization over Graphs*) · Knight et al. 2011 (*Internet Topology Zoo*) ·
Orlowski et al. 2010 (*SNDlib*). Liste complète dans `docs/`.
