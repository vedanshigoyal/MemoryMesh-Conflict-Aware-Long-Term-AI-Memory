"""Contradiction engine: detects and resolves conflicts between memories."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

from memorymesh.memory_node import MemoryNode, MemoryStatus
from memorymesh.memory_graph import MemoryGraph, EdgeType


class Resolution(Enum):
    SUPERSEDE = "supersede"
    COEXIST = "coexist"
    REJECT_NEW = "reject_new"
    MERGE = "merge"


@dataclass
class Contradiction:
    existing: MemoryNode
    incoming: MemoryNode
    reason: str
    resolution: Resolution
    details: dict[str, Any]


class ContradictionEngine:
    """Detects contradictions between memories and determines resolution strategy."""

    def __init__(self, graph: MemoryGraph) -> None:
        self.graph = graph
        self._history: list[Contradiction] = []

    @property
    def history(self) -> list[Contradiction]:
        return list(self._history)

    def check_contradictions(self, incoming: MemoryNode) -> list[Contradiction]:
        existing = self.graph.find_by_triple(
            subject=incoming.subject,
            predicate=incoming.predicate,
        )
        contradictions = []
        for existing_node in existing:
            if existing_node.id == incoming.id:
                continue
            if existing_node.status != MemoryStatus.ACTIVE:
                continue
            if existing_node.obj == incoming.obj:
                continue
            contradiction = self._analyze(existing_node, incoming)
            contradictions.append(contradiction)
        return contradictions

    def _analyze(self, existing: MemoryNode, incoming: MemoryNode) -> Contradiction:
        if self._should_coexist(existing, incoming):
            return Contradiction(
                existing=existing,
                incoming=incoming,
                reason="Different contexts allow coexistence",
                resolution=Resolution.COEXIST,
                details={
                    "type": "contextual_coexistence",
                    "existing_context": existing.context,
                    "incoming_context": incoming.context,
                },
            )

        if existing.confidence > incoming.confidence + 0.3:
            return Contradiction(
                existing=existing,
                incoming=incoming,
                reason=(
                    f"Existing memory has significantly higher confidence "
                    f"({existing.confidence:.2f} vs {incoming.confidence:.2f})"
                ),
                resolution=Resolution.REJECT_NEW,
                details={
                    "type": "confidence_rejection",
                    "confidence_delta": existing.confidence - incoming.confidence,
                },
            )

        if incoming.confidence > existing.confidence + 0.3:
            return Contradiction(
                existing=existing,
                incoming=incoming,
                reason=(
                    f"Incoming memory has significantly higher confidence "
                    f"({incoming.confidence:.2f} vs {existing.confidence:.2f})"
                ),
                resolution=Resolution.SUPERSEDE,
                details={
                    "type": "confidence_supersession",
                    "confidence_delta": incoming.confidence - existing.confidence,
                },
            )

        if self._is_temporal_update(existing, incoming):
            return Contradiction(
                existing=existing,
                incoming=incoming,
                reason="Temporal update: newer information supersedes older",
                resolution=Resolution.SUPERSEDE,
                details={
                    "type": "temporal_supersession",
                    "old_value": existing.obj,
                    "new_value": incoming.obj,
                },
            )

        return Contradiction(
            existing=existing,
            incoming=incoming,
            reason="Conflicting information with similar confidence; both kept",
            resolution=Resolution.COEXIST,
            details={
                "type": "unresolved_conflict",
                "existing_confidence": existing.confidence,
                "incoming_confidence": incoming.confidence,
            },
        )

    def _is_temporal_update(self, existing: MemoryNode, incoming: MemoryNode) -> bool:
        if incoming.valid_from and existing.valid_from:
            if incoming.valid_from > existing.valid_from:
                if self._same_context(existing, incoming):
                    return True
        if incoming.created_at > existing.created_at:
            if incoming.confidence >= existing.confidence:
                if self._same_context(existing, incoming):
                    return True
        return False

    def _should_coexist(self, existing: MemoryNode, incoming: MemoryNode) -> bool:
        if not existing.context and not incoming.context:
            return False
        return not self._same_context(existing, incoming)

    def _same_context(self, a: MemoryNode, b: MemoryNode) -> bool:
        if not a.context and not b.context:
            return True
        if not a.context or not b.context:
            return True
        shared_keys = set(a.context.keys()) & set(b.context.keys())
        if not shared_keys:
            return True
        return all(a.context[k] == b.context[k] for k in shared_keys)

    def resolve(self, contradiction: Contradiction) -> None:
        self._history.append(contradiction)
        if contradiction.resolution == Resolution.SUPERSEDE:
            self._apply_supersession(contradiction)
        elif contradiction.resolution == Resolution.REJECT_NEW:
            self._apply_rejection(contradiction)
        elif contradiction.resolution == Resolution.COEXIST:
            self._apply_coexistence(contradiction)

    def _apply_supersession(self, c: Contradiction) -> None:
        c.existing.supersede(reason=c.reason)
        if c.existing.valid_until is None:
            c.existing.valid_until = c.incoming.valid_from or c.incoming.created_at
        self.graph.add_node(c.incoming)
        self.graph.add_edge(
            c.incoming.id, c.existing.id, EdgeType.SUPERSEDES,
            metadata={"reason": c.reason},
        )

    def _apply_rejection(self, c: Contradiction) -> None:
        c.incoming.retract(reason=c.reason)
        self.graph.add_node(c.incoming)
        self.graph.add_edge(
            c.existing.id, c.incoming.id, EdgeType.CONTRADICTS,
            metadata={"reason": c.reason, "winner": "existing"},
        )

    def _apply_coexistence(self, c: Contradiction) -> None:
        self.graph.add_node(c.incoming)
        self.graph.add_edge(
            c.incoming.id, c.existing.id, EdgeType.CONTRADICTS,
            metadata={"reason": c.reason, "resolution": "coexist"},
        )
        self.graph.add_edge(
            c.existing.id, c.incoming.id, EdgeType.CONTRADICTS,
            metadata={"reason": c.reason, "resolution": "coexist"},
        )
