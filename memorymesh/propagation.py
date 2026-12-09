"""Belief propagation: cascade invalidation through dependency chains."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from memorymesh.memory_node import MemoryNode, MemoryStatus
from memorymesh.memory_graph import MemoryGraph, EdgeType


@dataclass
class PropagationEvent:
    source_id: str
    affected_id: str
    old_status: str
    new_status: str
    reason: str
    depth: int


class BeliefPropagator:
    """Cascades status changes through dependency and derivation edges."""

    def __init__(self, graph: MemoryGraph) -> None:
        self.graph = graph
        self._history: list[PropagationEvent] = []

    @property
    def history(self) -> list[PropagationEvent]:
        return list(self._history)

    def propagate(self, node_id: str, max_depth: int = 10) -> list[PropagationEvent]:
        node = self.graph.get_node(node_id)
        if not node:
            return []
        if node.status not in (MemoryStatus.RETRACTED, MemoryStatus.SUPERSEDED):
            return []

        events: list[PropagationEvent] = []
        visited: set[str] = set()
        self._cascade(node_id, node.status, events, visited, depth=0, max_depth=max_depth)
        self._history.extend(events)
        return events

    def _cascade(
        self,
        source_id: str,
        trigger_status: MemoryStatus,
        events: list[PropagationEvent],
        visited: set[str],
        depth: int,
        max_depth: int,
    ) -> None:
        if depth >= max_depth:
            return
        visited.add(source_id)

        dependents = self._find_dependents(source_id)
        for dep_node in dependents:
            if dep_node.id in visited:
                continue
            if dep_node.status != MemoryStatus.ACTIVE:
                continue

            has_other_support = self._has_alternative_support(dep_node.id, source_id)
            if has_other_support:
                continue

            old_status = dep_node.status.value
            reason = (
                f"Dependency '{source_id[:8]}...' was {trigger_status.value}; "
                f"no alternative support found"
            )

            dep_node.status = MemoryStatus.SUPERSEDED
            dep_node.metadata["invalidated_by"] = source_id
            dep_node.metadata["invalidation_reason"] = reason

            event = PropagationEvent(
                source_id=source_id,
                affected_id=dep_node.id,
                old_status=old_status,
                new_status=dep_node.status.value,
                reason=reason,
                depth=depth + 1,
            )
            events.append(event)

            self._cascade(dep_node.id, dep_node.status, events, visited, depth + 1, max_depth)

    def _find_dependents(self, node_id: str) -> list[MemoryNode]:
        dependents = []
        edges = self.graph.get_edges_to(node_id, EdgeType.DEPENDS_ON)
        for edge in edges:
            node = self.graph.get_node(edge.source_id)
            if node:
                dependents.append(node)

        derived_edges = self.graph.get_edges_to(node_id, EdgeType.DERIVED_FROM)
        for edge in derived_edges:
            node = self.graph.get_node(edge.source_id)
            if node:
                dependents.append(node)
        return dependents

    def _has_alternative_support(self, node_id: str, excluded_id: str) -> bool:
        deps = self.graph.get_edges_from(node_id, EdgeType.DEPENDS_ON)
        for edge in deps:
            if edge.target_id == excluded_id:
                continue
            target = self.graph.get_node(edge.target_id)
            if target and target.status == MemoryStatus.ACTIVE:
                return True

        derived = self.graph.get_edges_from(node_id, EdgeType.DERIVED_FROM)
        for edge in derived:
            if edge.target_id == excluded_id:
                continue
            target = self.graph.get_node(edge.target_id)
            if target and target.status == MemoryStatus.ACTIVE:
                return True

        support = self.graph.get_edges_to(node_id, EdgeType.SUPPORTS)
        for edge in support:
            if edge.source_id == excluded_id:
                continue
            source = self.graph.get_node(edge.source_id)
            if source and source.status == MemoryStatus.ACTIVE:
                return True

        return False

    def impact_analysis(self, node_id: str, max_depth: int = 10) -> dict[str, Any]:
        node = self.graph.get_node(node_id)
        if not node:
            return {"error": "node not found"}

        affected: list[dict[str, Any]] = []
        visited: set[str] = set()
        self._analyze_impact(node_id, affected, visited, 0, max_depth)

        return {
            "source_id": node_id,
            "source_content": node.content,
            "total_affected": len(affected),
            "affected": affected,
            "max_depth_reached": any(a["depth"] >= max_depth for a in affected),
        }

    def _analyze_impact(
        self,
        node_id: str,
        affected: list[dict[str, Any]],
        visited: set[str],
        depth: int,
        max_depth: int,
    ) -> None:
        if depth >= max_depth:
            return
        visited.add(node_id)

        dependents = self._find_dependents(node_id)
        for dep in dependents:
            if dep.id in visited or dep.status != MemoryStatus.ACTIVE:
                continue
            has_alt = self._has_alternative_support(dep.id, node_id)
            affected.append({
                "id": dep.id,
                "content": dep.content,
                "depth": depth + 1,
                "has_alternative_support": has_alt,
                "would_invalidate": not has_alt,
            })
            if not has_alt:
                self._analyze_impact(dep.id, affected, visited, depth + 1, max_depth)
