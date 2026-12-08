"""Provenance tracker: records source, confidence, and chain of custody for memories."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from memorymesh.memory_node import MemoryNode
from memorymesh.memory_graph import MemoryGraph, EdgeType


@dataclass
class ProvenanceRecord:
    memory_id: str
    source: str
    confidence: float
    timestamp: datetime
    derivation_chain: list[str] = field(default_factory=list)
    annotations: dict[str, Any] = field(default_factory=dict)


class ProvenanceTracker:
    """Tracks the origin and reliability of memories."""

    def __init__(self, graph: MemoryGraph) -> None:
        self.graph = graph
        self._records: dict[str, list[ProvenanceRecord]] = {}
        self._source_reliability: dict[str, float] = {}

    def record(self, node: MemoryNode, annotations: dict[str, Any] | None = None) -> ProvenanceRecord:
        derivation = self._build_derivation_chain(node.id)
        record = ProvenanceRecord(
            memory_id=node.id,
            source=node.source,
            confidence=node.confidence,
            timestamp=datetime.now(timezone.utc),
            derivation_chain=derivation,
            annotations=annotations or {},
        )
        self._records.setdefault(node.id, []).append(record)
        return record

    def set_source_reliability(self, source: str, reliability: float) -> None:
        self._source_reliability[source] = max(0.0, min(1.0, reliability))

    def get_source_reliability(self, source: str) -> float:
        return self._source_reliability.get(source, 0.5)

    def get_effective_confidence(self, node: MemoryNode) -> float:
        source_rel = self.get_source_reliability(node.source)
        return node.confidence * source_rel

    def get_provenance(self, memory_id: str) -> list[ProvenanceRecord]:
        return self._records.get(memory_id, [])

    def get_derivation_tree(self, memory_id: str) -> dict[str, Any]:
        node = self.graph.get_node(memory_id)
        if not node:
            return {}
        tree: dict[str, Any] = {
            "id": node.id,
            "content": node.content,
            "source": node.source,
            "confidence": node.confidence,
            "derived_from": [],
        }
        derived_edges = self.graph.get_edges_from(memory_id, EdgeType.DERIVED_FROM)
        for edge in derived_edges:
            child_tree = self.get_derivation_tree(edge.target_id)
            if child_tree:
                tree["derived_from"].append(child_tree)
        return tree

    def get_sources_for_subject(self, subject: str) -> dict[str, list[MemoryNode]]:
        nodes = self.graph.find_by_subject(subject)
        by_source: dict[str, list[MemoryNode]] = {}
        for node in nodes:
            by_source.setdefault(node.source, []).append(node)
        return by_source

    def _build_derivation_chain(self, memory_id: str) -> list[str]:
        chain = []
        visited = set()
        current = memory_id
        while current and current not in visited:
            visited.add(current)
            derived_edges = self.graph.get_edges_from(current, EdgeType.DERIVED_FROM)
            if not derived_edges:
                break
            parent_id = derived_edges[0].target_id
            chain.append(parent_id)
            current = parent_id
        return chain
