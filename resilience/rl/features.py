from __future__ import annotations
import torch
import networkx as nx
from torch_geometric.data import Data
from resilience.contracts import Topology, TrafficMatrix, Scenario
from resilience.evaluation.fast_ecmp import ecmp_route

NODE_DIM = 4
LINK_DIM = 8
UTIL_CAP = 3.0           # utilisation tronquée à 300 % pour rester bornée


def failed_sets(topo: Topology, scenario: Scenario) -> tuple[set[int], set[int]]:
    failed_links, failed_nodes = set(), set()
    for el in scenario.failed:
        kind, num = el.split(":"); num = int(num)
        if kind == "l": failed_links.add(num)
        elif kind == "n": failed_nodes.add(num)
        elif kind == "srlg": failed_links |= set(topo.srlg.get(num, ()))
    return failed_links, failed_nodes


def to_graph_data(topo: Topology, traffic: TrafficMatrix, scenario: Scenario) -> Data:
    """Réseau + scénario -> graphe PyG. Toutes les features sont normalisées (indépendantes
    de la taille du réseau et du volume de trafic) pour généraliser à des réseaux inconnus.

    nœuds  (4) : degré, trafic émis, trafic reçu (part du total), en panne
    liens  (8) : capacité, poids, en panne, pont, centralité, utilisation ECMP,
                 part du trafic total portée, saturé (utilisation > 1)
    """
    N, E = len(topo.nodes), len(topo.edges)
    pos = {n: i for i, n in enumerate(topo.nodes)}     # identifiants quelconques -> 0..N-1
    failed_links, failed_nodes = failed_sets(topo, scenario)

    routing = ecmp_route(topo, traffic, scenario)       # charge actuelle des liens survivants
    g = routing.graph
    bridges = set(nx.bridges(g)) if g.number_of_edges() else set()
    try:
        ebc = nx.edge_betweenness_centrality(g, weight="weight") if g.number_of_edges() else {}
    except Exception:
        ebc = {}

    total = traffic.total or 1.0
    deg = {n: (g.degree(n) if n in g else 0) for n in topo.nodes}
    dout = {n: 0.0 for n in topo.nodes}
    din = {n: 0.0 for n in topo.nodes}
    for (s, t), d in traffic.demands.items():
        if s in dout and t in din:                       # demande vers un nœud absent : ignorée
            dout[s] += d; din[t] += d
    maxdeg = max(1, max(deg.values(), default=1))
    x = torch.tensor([[deg[n] / maxdeg, dout[n] / total, din[n] / total, float(n in failed_nodes)]
                      for n in topo.nodes], dtype=torch.float)

    maxcap = max(topo.capacity.values()) if topo.capacity else 1.0
    maxw = max(topo.weight.values()) if topo.weight else 1.0
    link_attr, endpoints = [], []
    for i, (u, v) in enumerate(topo.edges):
        failed = float(i in failed_links or u in failed_nodes or v in failed_nodes)
        bridge = float((u, v) in bridges or (v, u) in bridges)
        bet = ebc.get((u, v), ebc.get((v, u), 0.0))
        cap = topo.capacity[(u, v)]
        load = routing.load.get(i, 0.0)
        util = min(load / cap, UTIL_CAP) if cap > 0 else 0.0
        link_attr.append([cap / maxcap, topo.weight[(u, v)] / maxw, failed, bridge, bet,
                          util / UTIL_CAP, load / total, float(util > 1.0)])
        endpoints.append([pos[u], pos[v]])
    link_attr = torch.tensor(link_attr, dtype=torch.float).reshape(E, LINK_DIM)
    endpoints = torch.tensor(endpoints, dtype=torch.long).reshape(E, 2)

    # arêtes de propagation (2 sens, liens vivants seulement)
    alive = (link_attr[:, 2] == 0).nonzero().flatten() if E else torch.empty(0, dtype=torch.long)
    src, dst = endpoints[alive, 0], endpoints[alive, 1]
    edge_index = torch.stack([torch.cat([src, dst]), torch.cat([dst, src])])
    edge_attr = torch.cat([link_attr[alive], link_attr[alive]])

    link_mask = torch.tensor([i not in failed_links for i in range(E)], dtype=torch.bool)

    data = Data(x=x, edge_index=edge_index, edge_attr=edge_attr)
    data.link_attr = link_attr
    data.link_endpoints = endpoints
    data.link_mask = link_mask
    data.num_links = E
    return data
