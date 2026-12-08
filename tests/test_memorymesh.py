"""Tests for the MemoryMesh system."""

from datetime import datetime, timedelta, timezone

from memorymesh import MemoryMesh, MemoryNode, MemoryStatus
from memorymesh.contradiction_engine import Resolution
from memorymesh.memory_graph import EdgeType


def make_time(hours_ago: float = 0) -> datetime:
    return datetime.now(timezone.utc) - timedelta(hours=hours_ago)


class TestMemoryNode:
    def test_creation(self):
        node = MemoryNode("Server A uses Python 3.10", "server_a", "python_version", "3.10")
        assert node.subject == "server_a"
        assert node.predicate == "python_version"
        assert node.obj == "3.10"
        assert node.status == MemoryStatus.ACTIVE
        assert node.confidence == 1.0

    def test_triple(self):
        node = MemoryNode("test", "s", "p", "o")
        assert node.triple == ("s", "p", "o")

    def test_confidence_clamping(self):
        node = MemoryNode("test", "s", "p", "o", confidence=1.5)
        assert node.confidence == 1.0
        node2 = MemoryNode("test", "s", "p", "o", confidence=-0.5)
        assert node2.confidence == 0.0

    def test_supersede(self):
        node = MemoryNode("test", "s", "p", "o")
        node.supersede("newer info")
        assert node.status == MemoryStatus.SUPERSEDED

    def test_retract(self):
        node = MemoryNode("test", "s", "p", "o")
        node.retract("was wrong")
        assert node.status == MemoryStatus.RETRACTED


class TestMemoryGraph:
    def test_add_and_get(self):
        mesh = MemoryMesh()
        node, _ = mesh.remember("test", "s", "p", "o")
        assert mesh.graph.get_node(node.id) is node

    def test_find_by_subject(self):
        mesh = MemoryMesh()
        mesh.remember("test1", "server_a", "os", "linux")
        mesh.remember("test2", "server_a", "ram", "16gb")
        mesh.remember("test3", "server_b", "os", "windows")
        results = mesh.graph.find_by_subject("server_a")
        assert len(results) == 2

    def test_edges(self):
        mesh = MemoryMesh()
        n1, _ = mesh.remember("test1", "s", "p1", "o1")
        n2, _ = mesh.remember("test2", "s", "p2", "o2")
        mesh.add_support(n1.id, n2.id)
        edges = mesh.graph.get_edges_from(n1.id, EdgeType.SUPPORTS)
        assert len(edges) == 1
        assert edges[0].target_id == n2.id


class TestContradictionEngine:
    def test_temporal_supersession(self):
        mesh = MemoryMesh()
        old, _ = mesh.remember(
            "Server A uses Python 3.10",
            "server_a", "python_version", "3.10",
            source="admin", confidence=0.9,
            valid_from=make_time(48),
        )
        new, conflicts = mesh.remember(
            "Server A migrated to Python 3.12",
            "server_a", "python_version", "3.12",
            source="admin", confidence=0.95,
            valid_from=make_time(1),
        )
        assert len(conflicts) == 1
        assert conflicts[0].resolution == Resolution.SUPERSEDE
        assert old.status == MemoryStatus.SUPERSEDED
        assert new.status == MemoryStatus.ACTIVE

    def test_confidence_rejection(self):
        mesh = MemoryMesh()
        mesh.set_source_reliability("admin", 0.95)
        mesh.set_source_reliability("rumor", 0.3)
        strong, _ = mesh.remember(
            "Database runs PostgreSQL 15",
            "database", "engine", "postgresql_15",
            source="admin", confidence=0.95,
        )
        weak, conflicts = mesh.remember(
            "Database runs MySQL 8",
            "database", "engine", "mysql_8",
            source="rumor", confidence=0.4,
        )
        assert len(conflicts) == 1
        assert conflicts[0].resolution == Resolution.REJECT_NEW
        assert strong.status == MemoryStatus.ACTIVE
        assert weak.status == MemoryStatus.RETRACTED

    def test_contextual_coexistence(self):
        mesh = MemoryMesh()
        mesh.remember(
            "App uses React in frontend",
            "app", "framework", "react",
            context={"layer": "frontend"},
        )
        _, conflicts = mesh.remember(
            "App uses Django in backend",
            "app", "framework", "django",
            context={"layer": "backend"},
        )
        assert len(conflicts) == 1
        assert conflicts[0].resolution == Resolution.COEXIST

    def test_no_conflict_same_value(self):
        mesh = MemoryMesh()
        mesh.remember("Server runs Linux", "server", "os", "linux")
        _, conflicts = mesh.remember("Server runs Linux", "server", "os", "linux")
        assert len(conflicts) == 0


class TestTemporalReasoning:
    def test_history(self):
        mesh = MemoryMesh()
        mesh.remember("v1", "server", "version", "1.0", valid_from=make_time(72))
        mesh.remember("v2", "server", "version", "2.0", valid_from=make_time(24))
        mesh.remember("v3", "server", "version", "3.0", valid_from=make_time(1))
        history = mesh.history("server", "version")
        values = [h["value"] for h in history]
        assert values == ["1.0", "2.0", "3.0"]

    def test_view_at(self):
        mesh = MemoryMesh()
        mesh.remember(
            "Server uses v1", "server", "version", "1.0",
            valid_from=make_time(72),
        )
        mesh.remember(
            "Server uses v2", "server", "version", "2.0",
            valid_from=make_time(24),
        )
        past = make_time(48)
        view = mesh.view_at(past, subject="server")
        active_values = [n.obj for n in view if n.subject == "server"]
        assert "1.0" in active_values

    def test_expire_stale(self):
        mesh = MemoryMesh()
        mesh.remember(
            "Old fact", "topic", "fact", "old",
            valid_from=make_time(1000),
        )
        mesh.remember("New fact", "topic", "fact2", "new")
        expired = mesh.expire_stale(max_age=timedelta(hours=500))
        assert len(expired) >= 1


class TestProvenance:
    def test_source_reliability(self):
        mesh = MemoryMesh()
        mesh.set_source_reliability("official_docs", 0.95)
        mesh.set_source_reliability("user_report", 0.6)
        node, _ = mesh.remember(
            "API endpoint is /v2/data", "api", "endpoint", "/v2/data",
            source="official_docs", confidence=0.9,
        )
        eff = mesh.provenance.get_effective_confidence(node)
        assert eff > 0.8

    def test_provenance_records(self):
        mesh = MemoryMesh()
        node, _ = mesh.remember("fact", "s", "p", "o", source="admin")
        records = mesh.provenance.get_provenance(node.id)
        assert len(records) == 1
        assert records[0].source == "admin"


class TestRetrieval:
    def test_current_belief(self):
        mesh = MemoryMesh()
        mesh.remember(
            "Server A uses Python 3.10", "server_a", "python_version", "3.10",
            valid_from=make_time(48),
        )
        mesh.remember(
            "Server A uses Python 3.12", "server_a", "python_version", "3.12",
            valid_from=make_time(1),
        )
        belief = mesh.current_belief("server_a", "python_version")
        assert belief is not None
        assert belief.node.obj == "3.12"

    def test_recall_with_min_confidence(self):
        mesh = MemoryMesh()
        mesh.set_source_reliability("trusted", 0.9)
        mesh.set_source_reliability("untrusted", 0.2)
        mesh.remember("fact1", "s", "p1", "o1", source="trusted", confidence=0.9)
        mesh.remember("fact2", "s", "p2", "o2", source="untrusted", confidence=0.3)
        results = mesh.recall(subject="s", min_confidence=0.5)
        assert all(r.effective_confidence >= 0.5 for r in results)


class TestIntegration:
    def test_server_migration_scenario(self):
        mesh = MemoryMesh()
        mesh.set_source_reliability("ops_team", 0.95)
        mesh.set_source_reliability("monitoring", 0.85)

        py310, _ = mesh.remember(
            "Server A uses Python 3.10",
            "server_a", "python_version", "3.10",
            source="ops_team", confidence=0.95,
            valid_from=make_time(720),
        )
        py312, conflicts = mesh.remember(
            "Server A migrated to Python 3.12",
            "server_a", "python_version", "3.12",
            source="ops_team", confidence=0.98,
            valid_from=make_time(24),
        )
        assert len(conflicts) == 1
        assert py310.status == MemoryStatus.SUPERSEDED
        assert py312.status == MemoryStatus.ACTIVE

        belief = mesh.current_belief("server_a", "python_version")
        assert belief is not None
        assert belief.node.obj == "3.12"

        history = mesh.history("server_a", "python_version")
        assert len(history) == 2
        assert history[0]["value"] == "3.10"
        assert history[0]["status"] == "superseded"
        assert history[1]["value"] == "3.12"
        assert history[1]["status"] == "active"

    def test_multi_source_conflict(self):
        mesh = MemoryMesh()
        mesh.set_source_reliability("official", 0.95)
        mesh.set_source_reliability("blog_post", 0.5)

        mesh.remember(
            "API rate limit is 1000/min",
            "api", "rate_limit", "1000/min",
            source="official", confidence=0.95,
        )
        _, conflicts = mesh.remember(
            "API rate limit is 500/min",
            "api", "rate_limit", "500/min",
            source="blog_post", confidence=0.6,
        )
        belief = mesh.current_belief("api", "rate_limit")
        assert belief is not None
        assert belief.node.obj == "1000/min"

    def test_stats(self):
        mesh = MemoryMesh()
        mesh.remember("a", "s", "p", "o1", valid_from=make_time(48))
        mesh.remember("b", "s", "p", "o2", valid_from=make_time(1))
        stats = mesh.stats
        assert stats["total_memories"] == 2
        assert stats["contradictions_resolved"] == 1
