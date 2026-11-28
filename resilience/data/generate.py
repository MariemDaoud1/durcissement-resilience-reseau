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