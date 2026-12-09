"""Tests for belief propagation, conflict explainer, multi-agent simulation, and analytics."""

from datetime import datetime, timedelta, timezone

from memorymesh import MemoryMesh
from memorymesh.propagation import BeliefPropagator
from memorymesh.explainer import ConflictExplainer
from memorymesh.simulation import MultiAgentSimulation, AGENT_PRESETS
from memorymesh.contradiction_engine import Resolution


class TestBeliefPropagation:
    def test_cascade_on_retract(self):
        mesh = MemoryMesh()
        base, _ = mesh.remember("Region is us-east-1", "server", "region", "us-east-1",
                                source="ops", confidence=0.95)
        dependent, _ = mesh.remember("Latency is 45ms", "server", "latency", "45ms",
                                     source="monitor", confidence=0.8)
        mesh.add_dependency(dependent.id, base.id)

        mesh.retract(base.id, "Region changed")

        dep_node = mesh.graph.get_node(dependent.id)
        assert dep_node.status.value == "superseded"

    def test_cascade_depth(self):
        mesh = MemoryMesh()
        a, _ = mesh.remember("A", "chain", "step", "a", source="ops", confidence=0.9)
        b, _ = mesh.remember("B depends on A", "chain", "derived_b", "b", source="ops", confidence=0.9)
        c, _ = mesh.remember("C depends on B", "chain", "derived_c", "c", source="ops", confidence=0.9)
        mesh.add_dependency(b.id, a.id)
        mesh.add_dependency(c.id, b.id)

        mesh.retract(a.id, "Root invalidated")

        assert mesh.graph.get_node(b.id).status.value == "superseded"
        assert mesh.graph.get_node(c.id).status.value == "superseded"

    def test_alternative_support_prevents_cascade(self):
        mesh = MemoryMesh()
        a, _ = mesh.remember("Source A", "topic", "fact", "value_a", source="ops", confidence=0.9)
        b, _ = mesh.remember("Source B", "topic", "backup", "value_b", source="docs", confidence=0.9)
        dependent, _ = mesh.remember("Depends on both", "topic", "derived", "result",
                                      source="ops", confidence=0.8)
        mesh.add_dependency(dependent.id, a.id)
        mesh.add_dependency(dependent.id, b.id)

        mesh.retract(a.id, "One source gone")

        dep_node = mesh.graph.get_node(dependent.id)
        assert dep_node.status.value == "active"

    def test_impact_analysis(self):
        mesh = MemoryMesh()
        base, _ = mesh.remember("Base fact", "server", "os", "ubuntu",
                                source="ops", confidence=0.95)
        dep1, _ = mesh.remember("Dep 1", "server", "package", "nginx",
                                source="ops", confidence=0.9)
        dep2, _ = mesh.remember("Dep 2", "server", "config", "v2",
                                source="ops", confidence=0.85)
        mesh.add_dependency(dep1.id, base.id)
        mesh.add_dependency(dep2.id, base.id)

        impact = mesh.impact_analysis(base.id)
        assert impact["total_affected"] == 2
        assert all(a["would_invalidate"] for a in impact["affected"])

    def test_propagation_in_event_log(self):
        mesh = MemoryMesh()
        base, _ = mesh.remember("Base", "s", "p", "v1", source="ops", confidence=0.9)
        dep, _ = mesh.remember("Dep", "s", "dep", "v2", source="ops", confidence=0.9)
        mesh.add_dependency(dep.id, base.id)

        mesh.retract(base.id, "gone")

        retract_events = [e for e in mesh.event_log if e["type"] == "retract"]
        assert len(retract_events) == 1
        assert len(retract_events[0]["propagations"]) == 1


class TestConflictExplainer:
    def test_explain_supersession(self):
        mesh = MemoryMesh()
        mesh.set_source_reliability("ops", 0.95)
        mesh.remember("Python 3.10", "server", "python", "3.10",
                      source="ops", confidence=0.95,
                      valid_from=datetime.now(timezone.utc) - timedelta(days=30))
        _, conflicts = mesh.remember("Python 3.12", "server", "python", "3.12",
                                     source="ops", confidence=0.98,
                                     valid_from=datetime.now(timezone.utc) - timedelta(hours=1))

        assert len(conflicts) == 1
        event = mesh.event_log[-1]
        explanation = event["conflicts"][0]["explanation"]
        assert "supersed" in explanation.lower() or "replaces" in explanation.lower()
        assert "3.12" in explanation

    def test_explain_rejection(self):
        mesh = MemoryMesh()
        mesh.remember("Official: 1000/min", "api", "rate_limit", "1000/min",
                      source="docs", confidence=0.98)
        _, conflicts = mesh.remember("Blog: 500/min", "api", "rate_limit", "500/min",
                                     source="blog", confidence=0.4)

        assert conflicts[0].resolution == Resolution.REJECT_NEW
        event = mesh.event_log[-1]
        explanation = event["conflicts"][0]["explanation"]
        assert "reject" in explanation.lower()

    def test_explain_coexistence(self):
        mesh = MemoryMesh()
        mesh.remember("React frontend", "app", "framework", "react",
                      source="dev", confidence=0.9, context={"layer": "frontend"})
        _, conflicts = mesh.remember("Django backend", "app", "framework", "django",
                                     source="dev", confidence=0.9, context={"layer": "backend"})

        assert conflicts[0].resolution == Resolution.COEXIST
        event = mesh.event_log[-1]
        explanation = event["conflicts"][0]["explanation"]
        assert "coexist" in explanation.lower() or "context" in explanation.lower()

    def test_short_explanation(self):
        mesh = MemoryMesh()
        mesh.remember("A", "s", "p", "old", source="ops", confidence=0.98)
        _, conflicts = mesh.remember("B", "s", "p", "new", source="blog", confidence=0.3)

        event = mesh.event_log[-1]
        short = event["conflicts"][0]["explanation_short"]
        assert len(short) < len(event["conflicts"][0]["explanation"])


class TestMultiAgentSimulation:
    def test_simulation_runs(self):
        mesh = MemoryMesh()
        sim = MultiAgentSimulation(mesh)
        result = sim.run(ticks=10, seed=42)

        assert result.name == "Multi-Agent Knowledge Conflict"
        assert len(result.agents) == 4
        assert len(result.steps) == 10
        assert result.final_stats["total_memories"] > 0

    def test_simulation_produces_conflicts(self):
        mesh = MemoryMesh()
        sim = MultiAgentSimulation(mesh)
        result = sim.run(ticks=30, seed=42)

        total_conflicts = sum(len(s.conflicts) for s in result.steps)
        assert total_conflicts > 0

    def test_simulation_step(self):
        mesh = MemoryMesh()
        sim = MultiAgentSimulation(mesh)
        step = sim.step(tick=0)

        assert step.agent in [a.name for a in sim.agents]
        assert step.subject
        assert step.predicate
        assert step.obj

    def test_custom_agents(self):
        mesh = MemoryMesh()
        sim = MultiAgentSimulation(mesh, agents=["ops_lead", "junior_dev"])
        result = sim.run(ticks=5, seed=1)

        assert len(result.agents) == 2
        assert "Ops Lead" in result.agents
        assert "Junior Dev" in result.agents

    def test_source_reliability_set(self):
        mesh = MemoryMesh()
        sim = MultiAgentSimulation(mesh)

        assert mesh.provenance.get_source_reliability("ops_lead") == 0.95
        assert mesh.provenance.get_source_reliability("junior_dev") == 0.55


class TestAnalytics:
    def test_analytics_in_snapshot(self):
        mesh = MemoryMesh()
        mesh.remember("A", "s", "p", "v1", source="ops", confidence=0.9)
        mesh.remember("B", "s", "p", "v2", source="ops", confidence=0.95,
                      valid_from=datetime.now(timezone.utc) - timedelta(hours=1))

        snapshot = mesh.snapshot_for_viz()
        assert "analytics" in snapshot

        analytics = snapshot["analytics"]
        assert "resolution_counts" in analytics
        assert "source_reliability" in analytics
        assert "source_memories" in analytics
        assert "status_timeline" in analytics

    def test_analytics_resolution_counts(self):
        mesh = MemoryMesh()
        mesh.set_source_reliability("ops", 0.95)
        mesh.set_source_reliability("blog", 0.4)

        mesh.remember("A", "s", "p", "v1", source="ops", confidence=0.98)
        mesh.remember("B", "s", "p", "v2", source="blog", confidence=0.4)

        analytics = mesh.snapshot_for_viz()["analytics"]
        assert analytics["resolution_counts"].get("reject_new", 0) > 0

    def test_analytics_source_tracking(self):
        mesh = MemoryMesh()
        mesh.set_source_reliability("ops", 0.95)
        mesh.set_source_reliability("dev", 0.7)

        mesh.remember("A", "s1", "p1", "v1", source="ops", confidence=0.9)
        mesh.remember("B", "s2", "p2", "v2", source="dev", confidence=0.8)
        mesh.remember("C", "s3", "p3", "v3", source="ops", confidence=0.85)

        analytics = mesh.snapshot_for_viz()["analytics"]
        assert analytics["source_memories"]["ops"] == 2
        assert analytics["source_memories"]["dev"] == 1
        assert analytics["source_reliability"]["ops"] == 0.95

    def test_status_timeline(self):
        mesh = MemoryMesh()
        mesh.remember("A", "s", "p", "v1", source="ops", confidence=0.9)
        mesh.remember("B", "s", "q", "v2", source="ops", confidence=0.9)

        analytics = mesh.snapshot_for_viz()["analytics"]
        timeline = analytics["status_timeline"]
        assert len(timeline) == 2
        assert timeline[-1]["active"] >= 1

    def test_propagation_counted_in_analytics(self):
        mesh = MemoryMesh()
        base, _ = mesh.remember("Base", "s", "p", "v1", source="ops", confidence=0.9)
        dep, _ = mesh.remember("Dep", "s", "dep", "v2", source="ops", confidence=0.9)
        mesh.add_dependency(dep.id, base.id)
        mesh.retract(base.id, "gone")

        analytics = mesh.snapshot_for_viz()["analytics"]
        assert analytics["propagation_total"] >= 1
