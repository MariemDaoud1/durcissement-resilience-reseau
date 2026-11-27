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