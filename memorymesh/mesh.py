"""MemoryMesh: the top-level facade that orchestrates all subsystems."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from memorymesh.memory_node import MemoryNode, MemoryStatus
from memorymesh.memory_graph import MemoryGraph, EdgeType
from memorymesh.contradiction_engine import ContradictionEngine, Contradiction, Resolution
from memorymesh.temporal import TemporalReasoner
from memorymesh.provenance import ProvenanceTracker
from memorymesh.retrieval import ContextAwareRetriever, RetrievalResult
from memorymesh.propagation import BeliefPropagator
from memorymesh.explainer import ConflictExplainer
from memorymesh import serialization


class MemoryMesh:
    """Conflict-aware long-term AI memory system.

    Provides a unified API for storing, querying, and managing memories
    with automatic contradiction detection, temporal reasoning, and
    provenance tracking.
    """

    def __init__(self, default_decay_rate: float = 0.0) -> None:
        self.graph = MemoryGraph()
        self.contradictions = ContradictionEngine(self.graph)
        self.temporal = TemporalReasoner(self.graph)
        self.provenance = ProvenanceTracker(self.graph)
        self.retriever = ContextAwareRetriever(self.graph, self.provenance)
        self.propagator = BeliefPropagator(self.graph)
        self.explainer = ConflictExplainer(self.provenance)
        self.default_decay_rate = default_decay_rate
        self._event_log: list[dict[str, Any]] = []

    def remember(
        self,
        content: str,
        subject: str,
        predicate: str,
        obj: str,
        source: str = "unknown",
        confidence: float = 1.0,
        context: dict[str, Any] | None = None,
        valid_from: datetime | None = None,
        valid_until: datetime | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> tuple[MemoryNode, list[Contradiction]]:
        node = MemoryNode(
            content=content,
            subject=subject,
            predicate=predicate,
            obj=obj,
            source=source,
            confidence=confidence,
            context=context or {},
            valid_from=valid_from,
            valid_until=valid_until,
            metadata=metadata or {},
            decay_rate=self.default_decay_rate,
        )

        conflicts = self.contradictions.check_contradictions(node)

        if not conflicts:
            self.graph.add_node(node)
        else:
            for conflict in conflicts:
                self.contradictions.resolve(conflict)
            if node.status != MemoryStatus.RETRACTED:
                if node.id not in {n.id for n in self.graph.iter_all()}:
                    self.graph.add_node(node)

        self.provenance.record(node)

        propagation_events = []
        for c in conflicts:
            if c.resolution == Resolution.SUPERSEDE:
                propagation_events.extend(self.propagator.propagate(c.existing.id))

        event: dict[str, Any] = {
            "type": "remember",
            "node": node.to_dict(),
            "conflicts": [],
            "propagations": [],
        }
        for c in conflicts:
            event["conflicts"].append({
                "resolution": c.resolution.value,
                "reason": c.reason,
                "explanation": self.explainer.explain(c),
                "explanation_short": self.explainer.explain_short(c),
                "existing_id": c.existing.id,
                "existing_value": c.existing.obj,
                "incoming_value": c.incoming.obj,
            })
        for pe in propagation_events:
            event["propagations"].append({
                "source_id": pe.source_id,
                "affected_id": pe.affected_id,
                "old_status": pe.old_status,
                "new_status": pe.new_status,
                "reason": pe.reason,
                "depth": pe.depth,
            })
        self._event_log.append(event)

        return node, conflicts

    def recall(
        self,
        subject: str | None = None,
        predicate: str | None = None,
        context: dict[str, Any] | None = None,
        include_historical: bool = False,
        min_confidence: float = 0.0,
    ) -> list[RetrievalResult]:
        return self.retriever.query(
            subject=subject,
            predicate=predicate,
            context=context,
            include_historical=include_historical,
            min_confidence=min_confidence,
        )

    def current_belief(self, subject: str, predicate: str,
                       context: dict[str, Any] | None = None) -> RetrievalResult | None:
        return self.retriever.get_current_belief(subject, predicate, context)

    def history(self, subject: str, predicate: str) -> list[dict]:
        return self.temporal.get_evolution_chain(subject, predicate)

    def view_at(self, timestamp: datetime, subject: str | None = None) -> list[MemoryNode]:
        return self.temporal.get_valid_at(timestamp, subject)

    def add_support(self, supporter_id: str, supported_id: str) -> None:
        self.graph.add_edge(supporter_id, supported_id, EdgeType.SUPPORTS)

    def add_dependency(self, dependent_id: str, dependency_id: str) -> None:
        self.graph.add_edge(dependent_id, dependency_id, EdgeType.DEPENDS_ON)

    def derive(self, derived: MemoryNode, source_id: str) -> None:
        if derived.id not in {n.id for n in self.graph.iter_all()}:
            self.graph.add_node(derived)
        self.graph.add_edge(derived.id, source_id, EdgeType.DERIVED_FROM)

    def set_source_reliability(self, source: str, reliability: float) -> None:
        self.provenance.set_source_reliability(source, reliability)

    def expire_stale(self, max_age: timedelta | None = None) -> list[MemoryNode]:
        return self.temporal.expire_stale_memories(max_age)

    def retract(self, memory_id: str, reason: str = "") -> bool:
        node = self.graph.get_node(memory_id)
        if not node:
            return False
        node.retract(reason)
        propagation_events = self.propagator.propagate(memory_id)
        self._event_log.append({
            "type": "retract",
            "node": node.to_dict(),
            "conflicts": [],
            "propagations": [
                {
                    "source_id": pe.source_id,
                    "affected_id": pe.affected_id,
                    "old_status": pe.old_status,
                    "new_status": pe.new_status,
                    "reason": pe.reason,
                    "depth": pe.depth,
                }
                for pe in propagation_events
            ],
        })
        return True

    def impact_analysis(self, memory_id: str) -> dict[str, Any]:
        return self.propagator.impact_analysis(memory_id)

    @property
    def event_log(self) -> list[dict[str, Any]]:
        return list(self._event_log)

    @property
    def stats(self) -> dict[str, Any]:
        nodes = list(self.graph.iter_all())
        by_status: dict[str, int] = {}
        for node in nodes:
            by_status[node.status.value] = by_status.get(node.status.value, 0) + 1
        return {
            "total_memories": len(nodes),
            "by_status": by_status,
            "total_edges": self.graph.edge_count,
            "contradictions_resolved": len(self.contradictions.history),
        }

    def export_json(self) -> dict[str, Any]:
        return serialization.export_mesh(self)

    def save(self, path: str | Path) -> None:
        serialization.save_to_file(self, path)

    def load(self, path: str | Path) -> None:
        serialization.load_from_file(self, path)

    def run_scenario(self, path: str | Path) -> Any:
        from memorymesh.scenarios import load_scenario_data, run_scenario
        data = load_scenario_data(path)
        return run_scenario(self, data)

    def snapshot_for_viz(self) -> dict[str, Any]:
        nodes = []
        for node in self.graph.iter_all():
            d = node.to_dict()
            d["edges_out"] = []
            for edge in self.graph.get_edges_from(node.id):
                d["edges_out"].append({
                    "target_id": edge.target_id,
                    "edge_type": edge.edge_type.value,
                    "weight": edge.weight,
                })
            nodes.append(d)

        edges = []
        for edge in self.graph._edges:
            edges.append({
                "source": edge.source_id,
                "target": edge.target_id,
                "type": edge.edge_type.value,
                "weight": edge.weight,
            })

        return {
            "nodes": nodes,
            "edges": edges,
            "stats": self.stats,
            "events": self._event_log,
            "analytics": self._compute_analytics(),
        }

    def _compute_analytics(self) -> dict[str, Any]:
        resolution_counts: dict[str, int] = {}
        source_conflicts: dict[str, int] = {}
        source_memories: dict[str, int] = {}
        propagation_total = 0

        for event in self._event_log:
            for c in event.get("conflicts", []):
                res = c["resolution"]
                resolution_counts[res] = resolution_counts.get(res, 0) + 1
            propagation_total += len(event.get("propagations", []))

        for node in self.graph.iter_all():
            src = node.source
            source_memories[src] = source_memories.get(src, 0) + 1

        for event in self._event_log:
            for c in event.get("conflicts", []):
                node_data = event.get("node", {})
                src = node_data.get("source", "unknown")
                source_conflicts[src] = source_conflicts.get(src, 0) + 1

        source_reliability = {}
        for src in source_memories:
            source_reliability[src] = round(
                self.provenance.get_source_reliability(src), 2
            )

        status_timeline = []
        running_status: dict[str, int] = {}
        for i, event in enumerate(self._event_log):
            node_data = event.get("node", {})
            status = node_data.get("status", "active")
            running_status[status] = running_status.get(status, 0) + 1
            for c in event.get("conflicts", []):
                if c["resolution"] == "supersede":
                    running_status["active"] = max(0, running_status.get("active", 1) - 1)
                    running_status["superseded"] = running_status.get("superseded", 0) + 1
                elif c["resolution"] == "reject_new":
                    running_status["retracted"] = running_status.get("retracted", 0) + 1
                    running_status["active"] = max(0, running_status.get("active", 1) - 1)
            status_timeline.append({
                "step": i,
                "active": running_status.get("active", 0),
                "superseded": running_status.get("superseded", 0),
                "retracted": running_status.get("retracted", 0),
                "contradicted": running_status.get("contradicted", 0),
            })

        return {
            "resolution_counts": resolution_counts,
            "source_reliability": source_reliability,
            "source_memories": source_memories,
            "source_conflicts": source_conflicts,
            "propagation_total": propagation_total,
            "status_timeline": status_timeline,
        }
