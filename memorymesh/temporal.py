"""Temporal reasoning: tracks validity windows and temporal precedence."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from memorymesh.memory_node import MemoryNode, MemoryStatus
from memorymesh.memory_graph import MemoryGraph, EdgeType


@dataclass
class TemporalView:
    """A snapshot of what was believed true at a specific point in time."""
    timestamp: datetime
    active_memories: list[MemoryNode]
    expired_memories: list[MemoryNode]


class TemporalReasoner:
    """Reasons about the temporal validity and evolution of memories."""

    def __init__(self, graph: MemoryGraph) -> None:
        self.graph = graph

    def get_valid_at(self, timestamp: datetime, subject: str | None = None) -> list[MemoryNode]:
        results = []
        for node in self.graph.iter_all():
            if subject and node.subject != subject:
                continue
            if node.valid_from and node.valid_from > timestamp:
                continue
            if node.valid_until and node.valid_until <= timestamp:
                continue
            if node.status in (MemoryStatus.RETRACTED,):
                continue
            results.append(node)
        return results

    def get_temporal_view(self, timestamp: datetime) -> TemporalView:
        active = []
        expired = []
        for node in self.graph.iter_all():
            if node.valid_from and node.valid_from > timestamp:
                continue
            if node.valid_until and node.valid_until <= timestamp:
                expired.append(node)
            elif node.status != MemoryStatus.RETRACTED:
                active.append(node)
        return TemporalView(
            timestamp=timestamp,
            active_memories=active,
            expired_memories=expired,
        )

    def get_history(self, subject: str, predicate: str) -> list[MemoryNode]:
        nodes = self.graph.find_by_triple(subject=subject, predicate=predicate)
        return sorted(nodes, key=lambda n: n.valid_from or n.created_at)

    def expire_stale_memories(self, max_age: timedelta | None = None) -> list[MemoryNode]:
        now = datetime.now(timezone.utc)
        expired = []
        for node in self.graph.get_active_nodes():
            if node.valid_until and node.valid_until <= now:
                node.status = MemoryStatus.EXPIRED
                expired.append(node)
            elif max_age and node.valid_from:
                if now - node.valid_from > max_age:
                    node.status = MemoryStatus.EXPIRED
                    node.valid_until = now
                    expired.append(node)
        return expired

    def get_evolution_chain(self, subject: str, predicate: str) -> list[dict]:
        history = self.get_history(subject, predicate)
        chain = []
        for i, node in enumerate(history):
            entry = {
                "node": node,
                "value": node.obj,
                "valid_from": node.valid_from,
                "valid_until": node.valid_until,
                "status": node.status.value,
                "superseded_by": None,
            }
            superseding_edges = self.graph.get_edges_to(node.id, EdgeType.SUPERSEDES)
            if superseding_edges:
                successor = self.graph.get_node(superseding_edges[0].source_id)
                if successor:
                    entry["superseded_by"] = successor.obj
            chain.append(entry)
        return chain
