"""Memory graph: directed graph of memories and their relationships."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Iterator

from memorymesh.memory_node import MemoryNode, MemoryStatus


class EdgeType(Enum):
    SUPERSEDES = "supersedes"
    CONTRADICTS = "contradicts"
    SUPPORTS = "supports"
    DEPENDS_ON = "depends_on"
    DERIVED_FROM = "derived_from"
    RELATED_TO = "related_to"


@dataclass
class Edge:
    source_id: str
    target_id: str
    edge_type: EdgeType
    weight: float = 1.0
    metadata: dict = field(default_factory=dict)


class MemoryGraph:
    def __init__(self) -> None:
        self._nodes: dict[str, MemoryNode] = {}
        self._edges: list[Edge] = []
        self._adjacency: dict[str, list[Edge]] = {}
        self._reverse_adjacency: dict[str, list[Edge]] = {}
        self._subject_index: dict[str, set[str]] = {}
        self._predicate_index: dict[str, set[str]] = {}

    @property
    def node_count(self) -> int:
        return len(self._nodes)

    @property
    def edge_count(self) -> int:
        return len(self._edges)

    def add_node(self, node: MemoryNode) -> None:
        self._nodes[node.id] = node
        self._adjacency.setdefault(node.id, [])
        self._reverse_adjacency.setdefault(node.id, [])
        self._subject_index.setdefault(node.subject, set()).add(node.id)
        self._predicate_index.setdefault(node.predicate, set()).add(node.id)

    def get_node(self, node_id: str) -> MemoryNode | None:
        return self._nodes.get(node_id)

    def remove_node(self, node_id: str) -> bool:
        if node_id not in self._nodes:
            return False
        node = self._nodes.pop(node_id)
        self._subject_index.get(node.subject, set()).discard(node_id)
        self._predicate_index.get(node.predicate, set()).discard(node_id)
        self._edges = [
            e for e in self._edges
            if e.source_id != node_id and e.target_id != node_id
        ]
        self._adjacency.pop(node_id, None)
        self._reverse_adjacency.pop(node_id, None)
        for edges in self._adjacency.values():
            edges[:] = [e for e in edges if e.target_id != node_id]
        for edges in self._reverse_adjacency.values():
            edges[:] = [e for e in edges if e.source_id != node_id]
        return True

    def add_edge(self, source_id: str, target_id: str, edge_type: EdgeType,
                 weight: float = 1.0, metadata: dict | None = None) -> Edge | None:
        if source_id not in self._nodes or target_id not in self._nodes:
            return None
        edge = Edge(source_id, target_id, edge_type, weight, metadata or {})
        self._edges.append(edge)
        self._adjacency[source_id].append(edge)
        self._reverse_adjacency[target_id].append(edge)
        return edge

    def get_edges_from(self, node_id: str, edge_type: EdgeType | None = None) -> list[Edge]:
        edges = self._adjacency.get(node_id, [])
        if edge_type:
            return [e for e in edges if e.edge_type == edge_type]
        return list(edges)

    def get_edges_to(self, node_id: str, edge_type: EdgeType | None = None) -> list[Edge]:
        edges = self._reverse_adjacency.get(node_id, [])
        if edge_type:
            return [e for e in edges if e.edge_type == edge_type]
        return list(edges)

    def find_by_subject(self, subject: str) -> list[MemoryNode]:
        ids = self._subject_index.get(subject, set())
        return [self._nodes[nid] for nid in ids if nid in self._nodes]

    def find_by_predicate(self, predicate: str) -> list[MemoryNode]:
        ids = self._predicate_index.get(predicate, set())
        return [self._nodes[nid] for nid in ids if nid in self._nodes]

    def find_by_triple(self, subject: str | None = None, predicate: str | None = None,
                       obj: str | None = None) -> list[MemoryNode]:
        candidates: set[str] | None = None
        if subject:
            candidates = self._subject_index.get(subject, set()).copy()
        if predicate:
            pred_ids = self._predicate_index.get(predicate, set())
            candidates = pred_ids if candidates is None else candidates & pred_ids
        if candidates is None:
            candidates = set(self._nodes.keys())
        results = []
        for nid in candidates:
            node = self._nodes.get(nid)
            if node and (obj is None or node.obj == obj):
                results.append(node)
        return results

    def get_active_nodes(self) -> list[MemoryNode]:
        return [n for n in self._nodes.values() if n.status == MemoryStatus.ACTIVE]

    def get_supersession_chain(self, node_id: str) -> list[MemoryNode]:
        chain = []
        visited = set()
        current = node_id
        while current and current not in visited:
            visited.add(current)
            node = self._nodes.get(current)
            if not node:
                break
            chain.append(node)
            superseding = self.get_edges_to(current, EdgeType.SUPERSEDES)
            current = superseding[0].source_id if superseding else None
        return chain

    def iter_all(self) -> Iterator[MemoryNode]:
        yield from self._nodes.values()
