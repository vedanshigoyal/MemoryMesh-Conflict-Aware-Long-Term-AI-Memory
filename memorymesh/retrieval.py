"""Context-aware retrieval: retrieves memories considering context, recency, and confidence."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from memorymesh.memory_node import MemoryNode, MemoryStatus
from memorymesh.memory_graph import MemoryGraph, EdgeType
from memorymesh.provenance import ProvenanceTracker


@dataclass
class RetrievalResult:
    node: MemoryNode
    relevance_score: float
    effective_confidence: float
    is_current: bool
    contradictions: list[MemoryNode]
    supporting: list[MemoryNode]


class ContextAwareRetriever:
    """Retrieves memories with awareness of context, temporal validity, and confidence."""

    def __init__(self, graph: MemoryGraph, provenance: ProvenanceTracker) -> None:
        self.graph = graph
        self.provenance = provenance

    def query(self, subject: str | None = None, predicate: str | None = None,
              context: dict[str, Any] | None = None,
              include_historical: bool = False,
              min_confidence: float = 0.0,
              limit: int = 50) -> list[RetrievalResult]:
        candidates = self.graph.find_by_triple(subject=subject, predicate=predicate)

        if not include_historical:
            candidates = [
                n for n in candidates
                if n.status in (MemoryStatus.ACTIVE, MemoryStatus.CONTRADICTED)
            ]

        results = []
        for node in candidates:
            eff_conf = self.provenance.get_effective_confidence(node)
            if eff_conf < min_confidence:
                continue

            relevance = self._compute_relevance(node, context)
            contradictions = self._find_contradictions(node)
            supporting = self._find_supporting(node)

            results.append(RetrievalResult(
                node=node,
                relevance_score=relevance,
                effective_confidence=eff_conf,
                is_current=node.is_currently_valid,
                contradictions=contradictions,
                supporting=supporting,
            ))

        results.sort(key=lambda r: (r.is_current, r.relevance_score, r.effective_confidence), reverse=True)
        return results[:limit]

    def get_current_belief(self, subject: str, predicate: str,
                           context: dict[str, Any] | None = None) -> RetrievalResult | None:
        results = self.query(
            subject=subject,
            predicate=predicate,
            context=context,
            include_historical=False,
        )
        current = [r for r in results if r.is_current]
        return current[0] if current else (results[0] if results else None)

    def get_with_history(self, subject: str, predicate: str) -> list[RetrievalResult]:
        return self.query(
            subject=subject,
            predicate=predicate,
            include_historical=True,
        )

    def _compute_relevance(self, node: MemoryNode, context: dict[str, Any] | None) -> float:
        score = node.confidence

        now = datetime.now(timezone.utc)
        if node.valid_from:
            age_hours = (now - node.valid_from).total_seconds() / 3600
            recency_factor = 1.0 / (1.0 + age_hours / 720)
            score *= (0.5 + 0.5 * recency_factor)

        if context and node.context:
            shared = set(context.keys()) & set(node.context.keys())
            if shared:
                matches = sum(1 for k in shared if context[k] == node.context[k])
                context_factor = matches / len(shared)
                score *= (0.5 + 0.5 * context_factor)

        supporting = self.graph.get_edges_to(node.id, EdgeType.SUPPORTS)
        score += 0.05 * len(supporting)

        return min(score, 1.0)

    def _find_contradictions(self, node: MemoryNode) -> list[MemoryNode]:
        edges = self.graph.get_edges_from(node.id, EdgeType.CONTRADICTS)
        edges += self.graph.get_edges_to(node.id, EdgeType.CONTRADICTS)
        ids = set()
        for e in edges:
            other = e.target_id if e.source_id == node.id else e.source_id
            ids.add(other)
        return [n for nid in ids if (n := self.graph.get_node(nid))]

    def _find_supporting(self, node: MemoryNode) -> list[MemoryNode]:
        edges = self.graph.get_edges_to(node.id, EdgeType.SUPPORTS)
        return [n for e in edges if (n := self.graph.get_node(e.source_id))]
