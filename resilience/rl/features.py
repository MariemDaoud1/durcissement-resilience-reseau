from __future__ import annotations
import torch
import networkx as nx
from torch_geometric.data import Data
from resilience.contracts import Topology, TrafficMatrix, Scenario
from resilience.evaluation.base import residual_graph


def to_graph_data(topo: Topology, traffic: TrafficMatrix, scenario: Scenario) -> Data:
    # Convertit un réseau + scénario en un graphe PyG avec features pour les nœuds et les liens.
    N, E = len(topo.nodes), len(topo.edges)

    # éléments en panne issus du scénario
    failed_links, failed_nodes = set(), set()
    for el in scenario.failed:
        kind, num = el.split(":"); num = int(num)
        if kind == "l": failed_links.add(num)
        elif kind == "n": failed_nodes.add(num)
        elif kind == "srlg": failed_links |= set(topo.srlg.get(num, ()))

    g = residual_graph(topo, scenario)           
    bridges = set(nx.bridges(g)) if g.number_of_edges() else set()
    try:
        ebc = nx.edge_betweenness_centrality(g, weight="weight") if g.number_of_edges() else {}
    except Exception:
        ebc = {}

    # features nœuds (ordre 0..N-1) : degré, trafic entrant/sortant, en panne
    deg = {n: (g.degree(n) if n in g else 0) for n in range(N)}
    dout = {n: 0.0 for n in range(N)}
    din = {n: 0.0 for n in range(N)}
    for (s, t), d in traffic.demands.items():
        dout[s] += d; din[t] += d
    maxdeg = max(1, max(deg.values()))
    x = torch.tensor([[deg[n] / maxdeg, dout[n], din[n], float(n in failed_nodes)]
                      for n in range(N)], dtype=torch.float)

    # features liens (ordre topo.edges) : capacité, poids, en panne, pont, centralité
    maxcap = max(topo.capacity.values()) if topo.capacity else 1.0
    link_attr, endpoints = [], []
    for i, (u, v) in enumerate(topo.edges):
        failed = float(i in failed_links or u in failed_nodes or v in failed_nodes)
        bridge = float((u, v) in bridges or (v, u) in bridges)
        bet = ebc.get((u, v), ebc.get((v, u), 0.0))
        link_attr.append([topo.capacity[(u, v)] / maxcap, topo.weight[(u, v)], failed, bridge, bet])
        endpoints.append([u, v])
    link_attr = torch.tensor(link_attr, dtype=torch.float)
    endpoints = torch.tensor(endpoints, dtype=torch.long)

    # arêtes de propagation (2 sens, liens vivants seulement)
    ei, eattr = [], []
    for i, (u, v) in enumerate(topo.edges):
        if link_attr[i, 2] > 0:                  
            continue
        ei += [[u, v], [v, u]]
        eattr += [link_attr[i].tolist(), link_attr[i].tolist()]
    edge_index = (torch.tensor(ei, dtype=torch.long).t().contiguous()
                  if ei else torch.empty((2, 0), dtype=torch.long))
    edge_attr = torch.tensor(eattr, dtype=torch.float) if eattr else torch.empty((0, 5))

    # masque d'action : liens encore attaquables
    link_mask = torch.tensor([i not in failed_links for i in range(E)], dtype=torch.bool)

    data = Data(x=x, edge_index=edge_index, edge_attr=edge_attr)
    data.link_attr = link_attr           
    data.link_endpoints = endpoints       
    data.link_mask = link_mask            
    data.num_links = E
    return data