"""Tests for new features: decay, serialization, scenarios."""

import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

from memorymesh import MemoryMesh, MemoryNode, MemoryStatus
from memorymesh.serialization import export_mesh, import_mesh
from memorymesh.scenarios import load_scenario_data, run_scenario


def make_time(hours_ago: float = 0) -> datetime:
    return datetime.now(timezone.utc) - timedelta(hours=hours_ago)


class TestConfidenceDecay:
    def test_no_decay_by_default(self):
        node = MemoryNode("test", "s", "p", "o", confidence=0.9)
        assert node.effective_confidence == 0.9

    def test_decay_reduces_confidence(self):
        node = MemoryNode(
            "test", "s", "p", "o",
            confidence=1.0,
            decay_rate=0.01,
            valid_from=make_time(100),
        )
        assert node.effective_confidence < 1.0
        assert node.effective_confidence > 0.0

    def test_higher_decay_rate_faster_reduction(self):
        base = make_time(100)
        slow = MemoryNode("test", "s", "p", "o", confidence=1.0, decay_rate=0.001, valid_from=base)
        fast = MemoryNode("test", "s", "p", "o", confidence=1.0, decay_rate=0.1, valid_from=base)
        assert slow.effective_confidence > fast.effective_confidence

    def test_mesh_default_decay(self):
        mesh = MemoryMesh(default_decay_rate=0.001)
        node, _ = mesh.remember("test", "s", "p", "o", valid_from=make_time(100))
        assert node.decay_rate == 0.001


class TestSerialization:
    def test_node_roundtrip(self):
        node = MemoryNode(
            "Server runs Python 3.12", "server", "python", "3.12",
            source="ops", confidence=0.95,
            context={"env": "prod"},
        )
        d = node.to_dict()
        restored = MemoryNode.from_dict(d)
        assert restored.subject == node.subject
        assert restored.predicate == node.predicate
        assert restored.obj == node.obj
        assert restored.source == node.source
        assert restored.confidence == node.confidence
        assert restored.context == node.context

    def test_mesh_export_import(self):
        mesh = MemoryMesh()
        mesh.set_source_reliability("admin", 0.95)
        mesh.remember("fact1", "s", "p", "v1", source="admin", valid_from=make_time(48))
        mesh.remember("fact2", "s", "p", "v2", source="admin", valid_from=make_time(1))

        exported = export_mesh(mesh)
        assert exported["version"] == "1.0"
        assert len(exported["graph"]["nodes"]) == 2

        mesh2 = MemoryMesh()
        import_mesh(mesh2, exported)
        assert mesh2.graph.node_count == 2
        assert mesh2.provenance.get_source_reliability("admin") == 0.95

    def test_save_load_file(self, tmp_path):
        mesh = MemoryMesh()
        mesh.remember("test", "s", "p", "o")
        path = tmp_path / "test_export.json"
        mesh.save(str(path))

        mesh2 = MemoryMesh()
        mesh2.load(str(path))
        assert mesh2.graph.node_count == 1

    def test_snapshot_for_viz(self):
        mesh = MemoryMesh()
        mesh.remember("test", "s", "p", "o")
        snap = mesh.snapshot_for_viz()
        assert "nodes" in snap
        assert "edges" in snap
        assert "stats" in snap
        assert "events" in snap
        assert len(snap["nodes"]) == 1


class TestScenarios:
    def test_load_scenario(self):
        path = Path(__file__).parent.parent / "scenarios" / "server_migration.json"
        data = load_scenario_data(path)
        assert data["name"] == "Infrastructure Migration"
        assert len(data["steps"]) > 0

    def test_run_server_migration(self):
        path = Path(__file__).parent.parent / "scenarios" / "server_migration.json"
        mesh = MemoryMesh()
        data = load_scenario_data(path)
        result = run_scenario(mesh, data)
        assert result.name == "Infrastructure Migration"
        assert len(result.steps) > 0
        assert result.final_stats["total_memories"] > 0
        assert result.final_stats["contradictions_resolved"] > 0

    def test_run_team_knowledge(self):
        path = Path(__file__).parent.parent / "scenarios" / "team_knowledge.json"
        mesh = MemoryMesh()
        data = load_scenario_data(path)
        result = run_scenario(mesh, data)
        assert result.name == "Team Knowledge Conflicts"
        assert result.final_stats["total_memories"] > 0

    def test_query_steps_return_results(self):
        path = Path(__file__).parent.parent / "scenarios" / "server_migration.json"
        mesh = MemoryMesh()
        data = load_scenario_data(path)
        result = run_scenario(mesh, data)
        query_steps = [s for s in result.steps if s.action == "query"]
        assert len(query_steps) > 0
        for qs in query_steps:
            assert "results" in qs.details


class TestEventLog:
    def test_events_recorded(self):
        mesh = MemoryMesh()
        mesh.remember("test", "s", "p", "o")
        assert len(mesh.event_log) == 1
        assert mesh.event_log[0]["type"] == "remember"

    def test_conflict_events(self):
        mesh = MemoryMesh()
        mesh.remember("v1", "s", "p", "o1", valid_from=make_time(48))
        mesh.remember("v2", "s", "p", "o2", valid_from=make_time(1))
        assert len(mesh.event_log) == 2
        assert len(mesh.event_log[1]["conflicts"]) == 1
