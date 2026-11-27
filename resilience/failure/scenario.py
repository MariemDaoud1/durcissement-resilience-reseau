from resilience.contracts import Topology, FailureModel, Scenario, ElementId


def elements(topo: Topology, fm: FailureModel) -> list[ElementId]:
    #Liste tous les éléments qu'on a le droit de faire tomber
    out: list[ElementId] = []
    if "link" in fm.allowed_kinds:
        out += [f"l:{i}" for i in range(len(topo.edges))]
    if "node" in fm.allowed_kinds:
        out += [f"n:{n}" for n in topo.nodes]
    if "srlg" in fm.allowed_kinds:
        out += [f"srlg:{k}" for k in topo.srlg]
    return out


def valid(scenario: Scenario, fm: FailureModel) -> bool:
    return len(scenario) <= fm.k