#!/usr/bin/env python3
"""MemoryMesh demonstration: intentionally conflicting information scenarios.

Shows how the system handles:
- Temporal supersession (version upgrades)
- Confidence-based rejection (unreliable sources)
- Contextual coexistence (different environments)
- Multi-source conflicts
- Historical queries ("what did we believe then?")
"""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from memorymesh import MemoryMesh


def hours_ago(h: float) -> datetime:
    return datetime.now(timezone.utc) - timedelta(hours=h)


def divider(title: str) -> None:
    print(f"\n{'=' * 60}")
    print(f"  {title}")
    print(f"{'=' * 60}\n")


def main() -> None:
    mesh = MemoryMesh()

    # Configure source reliability
    mesh.set_source_reliability("ops_team", 0.95)
    mesh.set_source_reliability("monitoring_system", 0.85)
    mesh.set_source_reliability("developer_chat", 0.5)
    mesh.set_source_reliability("official_docs", 0.98)
    mesh.set_source_reliability("blog_post", 0.4)

    # ----------------------------------------------------------------
    divider("SCENARIO 1: Server Migration (Temporal Supersession)")
    # ----------------------------------------------------------------

    print("Storing: 'Server A uses Python 3.10' (from 30 days ago)")
    py310, _ = mesh.remember(
        "Server A uses Python 3.10",
        "server_a", "python_version", "3.10",
        source="ops_team", confidence=0.95,
        valid_from=hours_ago(720),
    )

    print("Storing: 'Server A migrated to Python 3.12' (from yesterday)")
    py312, conflicts = mesh.remember(
        "Server A migrated to Python 3.12",
        "server_a", "python_version", "3.12",
        source="ops_team", confidence=0.98,
        valid_from=hours_ago(24),
    )

    print(f"\nConflicts detected: {len(conflicts)}")
    for c in conflicts:
        print(f"  Resolution: {c.resolution.value}")
        print(f"  Reason: {c.reason}")

    print(f"\nPython 3.10 status: {py310.status.value}")
    print(f"Python 3.12 status: {py312.status.value}")

    belief = mesh.current_belief("server_a", "python_version")
    print(f"\nCurrent belief about Server A's Python version: {belief.node.obj}")

    print("\nEvolution chain:")
    for entry in mesh.history("server_a", "python_version"):
        superseded = f" -> superseded by {entry['superseded_by']}" if entry["superseded_by"] else ""
        print(f"  {entry['value']} [{entry['status']}]{superseded}")

    # ----------------------------------------------------------------
    divider("SCENARIO 2: Contradicting Sources (Confidence-Based)")
    # ----------------------------------------------------------------

    print("Storing: 'API rate limit is 1000/min' (official docs, high confidence)")
    official, _ = mesh.remember(
        "API rate limit is 1000 requests per minute",
        "api_v2", "rate_limit", "1000/min",
        source="official_docs", confidence=0.98,
    )

    print("Storing: 'API rate limit is 500/min' (blog post, low confidence)")
    blog, conflicts = mesh.remember(
        "API rate limit is 500 requests per minute",
        "api_v2", "rate_limit", "500/min",
        source="blog_post", confidence=0.5,
    )

    print(f"\nConflicts detected: {len(conflicts)}")
    for c in conflicts:
        print(f"  Resolution: {c.resolution.value}")
        print(f"  Reason: {c.reason}")

    print(f"\nOfficial docs memory status: {official.status.value}")
    print(f"Blog post memory status: {blog.status.value}")

    belief = mesh.current_belief("api_v2", "rate_limit")
    print(f"Current belief: {belief.node.obj} (from {belief.node.source})")

    # ----------------------------------------------------------------
    divider("SCENARIO 3: Context-Dependent Coexistence")
    # ----------------------------------------------------------------

    print("Storing: 'App uses React' (frontend context)")
    react, _ = mesh.remember(
        "The application uses React for its frontend",
        "myapp", "framework", "react",
        source="developer_chat", confidence=0.9,
        context={"layer": "frontend"},
    )

    print("Storing: 'App uses Django' (backend context)")
    django, conflicts = mesh.remember(
        "The application uses Django for its backend",
        "myapp", "framework", "django",
        source="developer_chat", confidence=0.9,
        context={"layer": "backend"},
    )

    print(f"\nConflicts detected: {len(conflicts)}")
    for c in conflicts:
        print(f"  Resolution: {c.resolution.value}")
        print(f"  Reason: {c.reason}")

    print(f"\nReact status: {react.status.value}")
    print(f"Django status: {django.status.value}")

    results = mesh.recall(subject="myapp", predicate="framework")
    print(f"\nAll framework beliefs for myapp:")
    for r in results:
        ctx = r.node.context.get("layer", "unspecified")
        print(f"  {r.node.obj} (layer={ctx}, confidence={r.effective_confidence:.2f})")

    # ----------------------------------------------------------------
    divider("SCENARIO 4: Time Travel Query")
    # ----------------------------------------------------------------

    print("What did we believe about Server A 2 days ago?")
    past_view = mesh.view_at(hours_ago(48), subject="server_a")
    for node in past_view:
        print(f"  {node.content} [{node.status.value}]")

    print("\nWhat do we believe about Server A now?")
    current = mesh.recall(subject="server_a")
    for r in current:
        print(f"  {r.node.content} [current={r.is_current}]")

    # ----------------------------------------------------------------
    divider("SCENARIO 5: Dependency Chain")
    # ----------------------------------------------------------------

    print("Storing: 'Server A is in us-east-1'")
    region, _ = mesh.remember(
        "Server A is deployed in us-east-1",
        "server_a", "region", "us-east-1",
        source="ops_team", confidence=0.99,
    )

    print("Storing: 'Server A latency is 45ms' (depends on region)")
    latency, _ = mesh.remember(
        "Server A has 45ms latency from NYC",
        "server_a", "latency_nyc", "45ms",
        source="monitoring_system", confidence=0.8,
    )
    mesh.add_dependency(latency.id, region.id)

    print("Storing: 'Server A uses PostgreSQL 15' (supported by monitoring)")
    pg, _ = mesh.remember(
        "Server A database is PostgreSQL 15",
        "server_a", "database", "postgresql_15",
        source="ops_team", confidence=0.95,
    )
    mesh.add_support(latency.id, pg.id)

    print(f"\nDependencies of latency measurement:")
    deps = mesh.graph.get_edges_from(latency.id, edge_type=None)
    for edge in deps:
        target = mesh.graph.get_node(edge.target_id)
        if target:
            print(f"  {edge.edge_type.value} -> {target.content}")

    # ----------------------------------------------------------------
    divider("SCENARIO 6: Retraction")
    # ----------------------------------------------------------------

    print("Storing: 'Server B has 64GB RAM'")
    ram, _ = mesh.remember(
        "Server B has 64GB RAM",
        "server_b", "ram", "64gb",
        source="developer_chat", confidence=0.7,
    )
    print(f"Status: {ram.status.value}")

    print("\nRetracting: turns out that was wrong")
    mesh.retract(ram.id, reason="Incorrect information confirmed by ops team")
    print(f"Status after retraction: {ram.status.value}")

    belief = mesh.current_belief("server_b", "ram")
    print(f"Current belief about Server B RAM: {belief}")

    # ----------------------------------------------------------------
    divider("SYSTEM STATISTICS")
    # ----------------------------------------------------------------

    stats = mesh.stats
    print(f"Total memories stored: {stats['total_memories']}")
    print(f"By status:")
    for status, count in stats["by_status"].items():
        print(f"  {status}: {count}")
    print(f"Total relationship edges: {stats['total_edges']}")
    print(f"Contradictions resolved: {stats['contradictions_resolved']}")


if __name__ == "__main__":
    main()
