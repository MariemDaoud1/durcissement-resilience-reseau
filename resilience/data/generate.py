from __future__ import annotations
import random
from resilience.contracts import Topology, TrafficMatrix


def random_topology(n_nodes: int, graph_id: int, name: str, seed: int = 0,
                    extra_edges: int | None = None,
                    cap_range: tuple[int, int] = (5, 10)) -> Topology:
    # Génère une topologie aléatoire, avec n_nodes et un nombre d'arêtes aléatoire.
    rng = random.Random(seed)
    order = list(range(n_nodes))
    rng.shuffle(order)
    edges: set[tuple[int, int]] = set()
    for a, b in zip(order, order[1:]):                 
        edges.add((min(a, b), max(a, b)))
    target = (n_nodes - 1) + (extra_edges if extra_edges is not None else n_nodes // 2)
    tries = 0
    while len(edges) < target and tries < 100 * n_nodes:
        u, v = rng.sample(range(n_nodes), 2)
        edges.add((min(u, v), max(u, v)))
        tries += 1
    edges_t = tuple(sorted(edges))
    cap = {e: float(rng.randint(*cap_range)) for e in edges_t}
    w = {e: 1.0 for e in edges_t}
    return Topology(graph_id=graph_id, name=name, nodes=tuple(range(n_nodes)),
                    edges=edges_t, capacity=cap, weight=w)


def random_traffic(topo: Topology, n_demands: int = 5, seed: int = 0,
                   scale: float = 1.0) -> TrafficMatrix:
    # Génère une matrice de trafic aléatoire avec n_demands demandes.
    rng = random.Random(seed + 1000)
    nodes = list(topo.nodes)
    demands: dict[tuple[int, int], float] = {}
    for _ in range(n_demands):
        s, t = rng.sample(nodes, 2)
        demands[(s, t)] = demands.get((s, t), 0.0) + round(rng.uniform(1.0, 4.0) * scale, 1)
    return TrafficMatrix(demands)


def topology_library(n: int, sizes=(6, 8, 10), seed: int = 0):
    # Génère une bibliothèque de topologies aléatoires avec des tailles variées.
    rng = random.Random(seed)
    lib = []
    for i in range(n):
        size = rng.choice(sizes)
        topo = random_topology(size, graph_id=i, name=f"G{i}", seed=seed + i)
        traffic = random_traffic(topo, n_demands=max(3, size // 2), seed=seed + i)
        lib.append((topo, traffic))
    return lib

# ---------------------------------------------------------------- familles variées (v3)
FAMILIES = ("random", "waxman", "ring", "barabasi", "grid")


def _connected_edges(g, rng) -> set[tuple[int, int]]:
    # relie les composantes éventuelles pour garantir un graphe connexe
    import networkx as nx
    comps = [list(c) for c in nx.connected_components(g)]
    for a, b in zip(comps, comps[1:]):
        g.add_edge(rng.choice(a), rng.choice(b))
    return {(min(u, v), max(u, v)) for u, v in g.edges() if u != v}


def family_topology(n_nodes: int, graph_id: int, name: str, family: str = "random",
                    seed: int = 0, cap_choices=(10.0, 10.0, 25.0, 40.0)) -> Topology:
    """Topologies de familles différentes (aléatoire, géométrique de Waxman, anneau avec
    cordes, sans-échelle, grille) avec capacités hétérogènes et poids OSPF variés."""
    import networkx as nx
    rng = random.Random(seed)
    if family == "random":
        base = random_topology(n_nodes, graph_id, name, seed=seed)
        edges = set(base.edges)
    else:
        if family == "waxman":
            g = nx.waxman_graph(n_nodes, beta=0.6, alpha=0.35, seed=seed)
        elif family == "ring":
            g = nx.cycle_graph(n_nodes)
            for _ in range(max(1, n_nodes // 3)):
                u, v = rng.sample(range(n_nodes), 2)
                g.add_edge(u, v)
        elif family == "barabasi":
            g = nx.barabasi_albert_graph(n_nodes, 2, seed=seed)
        elif family == "grid":
            cols = max(2, int(round(n_nodes ** 0.5)))
            g = nx.convert_node_labels_to_integers(nx.grid_2d_graph((n_nodes + cols - 1) // cols, cols))
            g = g.subgraph(range(n_nodes)).copy()
        else:
            raise ValueError(f"famille inconnue : {family}")
        g.add_nodes_from(range(n_nodes))
        edges = _connected_edges(g, rng)
    edges_t = tuple(sorted(edges))
    cap = {e: float(rng.choice(cap_choices)) for e in edges_t}
    w = {e: float(rng.choice((1, 1, 1, 2, 3))) for e in edges_t}
    return Topology(graph_id=graph_id, name=name, nodes=tuple(range(n_nodes)),
                    edges=edges_t, capacity=cap, weight=w)


def scaled_traffic(topo: Topology, n_demands: int, target_mlu: float = 0.6,
                   seed: int = 0) -> TrafficMatrix:
    """Trafic de type gravitaire, mis à l'échelle pour que le réseau INTACT ait une MLU
    égale à `target_mlu` (réseau dimensionné de façon réaliste : la saturation après
    pannes devient alors un vrai enjeu)."""
    from resilience.contracts import Scenario
    from resilience.evaluation.fast_ecmp import ecmp_route
    rng = random.Random(seed + 7)
    mass = {n: rng.uniform(0.5, 2.0) for n in topo.nodes}
    demands: dict[tuple[int, int], float] = {}
    nodes = list(topo.nodes)
    for _ in range(n_demands):
        s, t = rng.sample(nodes, 2)
        demands[(s, t)] = demands.get((s, t), 0.0) + mass[s] * mass[t]
    tm = TrafficMatrix(demands)
    r = ecmp_route(topo, tm, Scenario())
    mlu = max((r.load.get(i, 0.0) / topo.capacity[e] for i, e in enumerate(topo.edges)), default=0.0)
    k = target_mlu / mlu if mlu > 0 else 1.0
    return TrafficMatrix({st: round(d * k, 4) for st, d in demands.items()})


def mixed_library(n: int, sizes=(8, 10, 12, 14), families=FAMILIES,
                  mlu_range=(0.4, 0.85), seed: int = 0):
    """Bibliothèque de réseaux variés (familles, tailles, charges) pour l'entraînement v3."""
    rng = random.Random(seed)
    lib = []
    for i in range(n):
        size = rng.choice(sizes)
        fam = families[i % len(families)]
        topo = family_topology(size, graph_id=i, name=f"{fam}{size}-{seed + i}",
                               family=fam, seed=seed + i)
        tm = scaled_traffic(topo, n_demands=rng.randint(size, 2 * size),
                            target_mlu=rng.uniform(*mlu_range), seed=seed + i)
        lib.append((topo, tm))
    return lib
