from __future__ import annotations
from dataclasses import dataclass, field
from typing import Literal, Mapping

Edge = tuple[int, int]
ElementId = str                         # "l:3" lien · "n:7" nœud · "srlg:2" groupe
ElementKind = Literal["link", "node", "srlg"]

@dataclass(frozen=True, slots=True)
class Topology:
    graph_id: int                        
    name: str                           
    nodes: tuple[int, ...]
    edges : tuple[Edge, ...]
    capacity: Mapping[Edge, float]
    weight: Mapping[Edge, float]
    srlg: Mapping[int, tuple[int, ...]] = field(default_factory=dict)  

@dataclass(frozen=True, slots=True)
class TrafficMatrix:
    demands: Mapping[tuple[int, int], float]   # (s, t) -> d_st
    @property
    def total(self) -> float:
        return float(sum(self.demands.values()))


@dataclass(frozen=True, slots=True)
class FailureModel:
    # nombre d'éléments qui peuvent tomber
    k: int                                    
    allowed_kinds: tuple[ElementKind, ...]      
    eval_budget: int                            # nb max d'appels à l'évaluateur


@dataclass(frozen=True, slots=True)
class Scenario:
    failed: frozenset[ElementId] = frozenset()
    def __len__(self) -> int:
        return len(self.failed)
    

@dataclass(frozen=True, slots=True)
class DamageResult:
    scenario: Scenario
    damage: float                               # part du trafic non acheminé ∈ [0,1]
    mlu: float                                  # utilisation max des liens
    mode: Literal["fast", "exact"]
    feasible: bool = True
    meta: Mapping[str, float] = field(default_factory=dict)   # stocker des infos supplémentaires