import json
import random
from resilience.contracts import Topology, TrafficMatrix


def load_traffic(path: str) -> TrafficMatrix:
    with open(path) as f:
        raw = json.load(f)
    return TrafficMatrix({(int(s), int(t)): float(d) for s, t, d in raw["demands"]})


def random_traffic(topo: Topology, seed: int = 0, scale: float = 1.0) -> TrafficMatrix:
    #Génère une matrice de trafic
    rng = random.Random(seed)
    return TrafficMatrix({(s, t): rng.uniform(0.1, 1.0) * scale
                          for s in topo.nodes for t in topo.nodes if s != t})