import csv
import networkx as nx 
from resilience.contracts import Topology


def load_graphml(path: str, graph_id: int, name: str, default_capacity: float = 1.0) -> Topology:
    #Charge une topologie depuis un fichier GraphML
    g = nx.read_graphml(path)
    g = nx.convert_node_labels_to_integers(g)        # nœuds en indices 0..n-1
    edges = tuple((min(int(u), int(v)), max(int(u), int(v))) for u, v in g.edges())
    cap = {e: float(g.edges[e].get("capacity", default_capacity)) for e in edges}
    w   = {e: float(g.edges[e].get("weight", 1.0)) for e in edges}
    return Topology(graph_id=graph_id, name=name, nodes=tuple(g.nodes()),
                    edges=edges, capacity=cap, weight=w)


def load_edgelist(path: str, graph_id: int, name: str) -> Topology:
    #Charge une topologie fournie par l'utilisateur, format CSV 
    edges, cap, w, nodes = [], {}, {}, set()
    with open(path) as f:
        for row in csv.DictReader(f):
            u, v = int(row["u"]), int(row["v"])
            e = (min(u, v), max(u, v))
            if u == v or e in cap:                 # boucle ou doublon (u,v)/(v,u) : ignoré
                continue
            edges.append(e)
            nodes |= {u, v}
            cap[e] = float(row.get("capacity") or 1.0)
            w[e]   = float(row.get("weight") or 1.0)
    return Topology(graph_id=graph_id, name=name, nodes=tuple(sorted(nodes)),
                    edges=tuple(edges), capacity=cap, weight=w)