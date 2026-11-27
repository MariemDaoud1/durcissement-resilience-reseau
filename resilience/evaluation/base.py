import networkx as nx
from resilience.contracts import Topology, Scenario


def residual_graph(topo: Topology, scenario: Scenario) -> nx.Graph:
    #Retire du graphe les éléments en panne
    failed_links: set[int] = set()
    failed_nodes: set[int] = set()
    for e in scenario.failed:
        kind, num = e.split(":")
        num = int(num)
        if kind == "l":
            failed_links.add(num)
        elif kind == "n":
            failed_nodes.add(num)
        elif kind == "srlg":
            failed_links |= set(topo.srlg[num])

    g = nx.Graph()
    g.add_nodes_from(n for n in topo.nodes if n not in failed_nodes)
    for i, (u, v) in enumerate(topo.edges):
        if i in failed_links or u in failed_nodes or v in failed_nodes:
            continue
        g.add_edge(u, v, capacity=topo.capacity[(u, v)],
                   weight=topo.weight[(u, v)], idx=i)
    return g