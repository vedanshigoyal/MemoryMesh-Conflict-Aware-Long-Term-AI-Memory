"""JSON export/import for MemoryMesh state."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TYPE_CHECKING

from memorymesh.memory_node import MemoryNode
from memorymesh.memory_graph import MemoryGraph, Edge, EdgeType

if TYPE_CHECKING:
    from memorymesh.mesh import MemoryMesh


def export_graph(graph: MemoryGraph) -> dict[str, Any]:
    nodes = [node.to_dict() for node in graph.iter_all()]
    edges = []
    for edge in graph._edges:
        edges.append({
            "source_id": edge.source_id,
            "target_id": edge.target_id,
            "edge_type": edge.edge_type.value,
            "weight": edge.weight,
            "metadata": edge.metadata,
        })
    return {"nodes": nodes, "edges": edges}


def import_graph(graph: MemoryGraph, data: dict[str, Any]) -> None:
    for node_data in data.get("nodes", []):
        node = MemoryNode.from_dict(node_data)
        graph.add_node(node)
    for edge_data in data.get("edges", []):
        graph.add_edge(
            edge_data["source_id"],
            edge_data["target_id"],
            EdgeType(edge_data["edge_type"]),
            weight=edge_data.get("weight", 1.0),
            metadata=edge_data.get("metadata", {}),
        )


def export_mesh(mesh: MemoryMesh) -> dict[str, Any]:
    return {
        "version": "1.0",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "graph": export_graph(mesh.graph),
        "source_reliability": dict(mesh.provenance._source_reliability),
        "stats": mesh.stats,
    }


def import_mesh(mesh: MemoryMesh, data: dict[str, Any]) -> None:
    import_graph(mesh.graph, data.get("graph", {}))
    for source, reliability in data.get("source_reliability", {}).items():
        mesh.set_source_reliability(source, reliability)


def save_to_file(mesh: MemoryMesh, path: str | Path) -> None:
    path = Path(path)
    data = export_mesh(mesh)
    path.write_text(json.dumps(data, indent=2, default=str))


def load_from_file(mesh: MemoryMesh, path: str | Path) -> None:
    path = Path(path)
    data = json.loads(path.read_text())
    import_mesh(mesh, data)
