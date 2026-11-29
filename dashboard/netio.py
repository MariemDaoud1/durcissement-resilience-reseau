from __future__ import annotations
import csv
import io

from resilience.contracts import Topology, TrafficMatrix

COLS = ["type", "source", "target", "capacity", "weight", "demand"]

CSV_MODELE = (
    "type,source,target,capacity,weight,demand\n"
    "link,0,1,10,1,\n"
    "link,0,2,10,1,\n"
    "link,1,2,8,2,\n"
    "link,1,3,5,1,\n"
    "link,2,4,6,1,\n"
    "link,3,4,6,1,\n"
    "demand,0,4,,,3\n"
    "demand,0,3,,,4\n"
    "demand,2,3,,,2\n"
)


def _num(x):
    if x is None or str(x).strip() == "":
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return "NaN"


# ------------------------------------------------- parsing + validation du CSV
def parse_unified(text: str):
    """Analyse un CSV unifié. Renvoie (links, demands, erreurs, avertissements).
    links = [(u, v, cap, w)] ; demands = [(s, t, d)]."""
    errors, warnings = [], []
    reader = csv.DictReader(io.StringIO(text))
    header = [(h or "").strip().lower() for h in (reader.fieldnames or [])]
    manquantes = [c for c in ("type", "source", "target") if c not in header]
    if manquantes:
        errors.append(f"Colonnes manquantes : {', '.join(manquantes)}. "
                      f"Attendu : {', '.join(COLS)}.")
        return [], [], errors, warnings

    links, demands = [], []
    seen_links, seen_dem, nodes = set(), set(), set()

    for i, raw in enumerate(reader, start=2):               # ligne 1 = en-tête
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}
        t = r.get("type", "").lower()
        try:
            s, d = int(float(r["source"])), int(float(r["target"]))
        except (ValueError, KeyError, TypeError):
            errors.append(f"Ligne {i} : source/target non entiers.")
            continue

        if t == "link":
            if s == d:
                errors.append(f"Ligne {i} : lien sur un même nœud ({s}).")
                continue
            cap, w = _num(r.get("capacity")), _num(r.get("weight"))
            if cap in (None, "NaN") or cap <= 0:
                errors.append(f"Ligne {i} : capacité manquante ou invalide (> 0 requise).")
                continue
            if w in (None, "NaN"):
                w = 1.0
            key = (min(s, d), max(s, d))
            if key in seen_links:
                warnings.append(f"Ligne {i} : lien {key[0]}–{key[1]} en double (ignoré).")
                continue
            seen_links.add(key)
            links.append((key[0], key[1], float(cap), float(w)))
            nodes |= {s, d}

        elif t == "demand":
            dem = _num(r.get("demand"))
            if dem in (None, "NaN") or dem <= 0:
                errors.append(f"Ligne {i} : demande manquante ou invalide (> 0 requise).")
                continue
            if (s, d) in seen_dem:
                warnings.append(f"Ligne {i} : demande {s}→{d} en double (ignorée).")
                continue
            seen_dem.add((s, d))
            demands.append((s, d, float(dem)))

        else:
            errors.append(f"Ligne {i} : type « {t} » inconnu (attendu : link ou demand).")

    for (s, d, _dem) in demands:
        orphan = next((n for n in (s, d) if n not in nodes), None)
        if orphan is not None:
            warnings.append(f"Demande {s}→{d} : le nœud {orphan} n'apparaît dans aucun lien.")

    if not links:
        errors.append("Aucun lien valide : impossible de construire le réseau.")
    return links, demands, errors, warnings


# ------------------------------------------------- éditeur (tableaux) -> modèle
def rows_to_links(rows):
    out, seen = [], set()
    for r in rows:
        try:
            u, v = int(r["source"]), int(r["target"])
        except (TypeError, ValueError, KeyError):
            continue
        if u == v:
            continue
        key = (min(u, v), max(u, v))
        if key in seen:
            continue
        try:
            cap = float(r.get("capacity") or 1.0)
            w = float(r.get("weight") or 1.0)
        except (TypeError, ValueError):
            continue
        if cap <= 0:
            continue
        seen.add(key)
        out.append((key[0], key[1], cap, w))
    return out


def rows_to_demands(rows):
    out, seen = [], set()
    for r in rows:
        try:
            s, t = int(r["source"]), int(r["target"])
            d = float(r["demand"])
        except (TypeError, ValueError, KeyError):
            continue
        if d <= 0 or (s, t) in seen:
            continue
        seen.add((s, t))
        out.append((s, t, d))
    return out


# ------------------------------------------------- modèle moteur
def to_network(links, demands, nom="Réseau"):
    edges = tuple((u, v) for (u, v, _c, _w) in links)
    cap = {(u, v): c for (u, v, c, _w) in links}
    wt = {(u, v): w for (u, v, _c, w) in links}
    nodes = tuple(sorted({n for e in edges for n in e}))
    topo = Topology(graph_id=1, name=nom, nodes=nodes, edges=edges, capacity=cap, weight=wt)
    traffic = TrafficMatrix({(s, t): d for (s, t, d) in demands})
    return topo, traffic
