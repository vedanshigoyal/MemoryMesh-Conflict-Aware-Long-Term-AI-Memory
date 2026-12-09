#!/usr/bin/env python3
"""MemoryMesh web visualization server.

Serves the interactive D3.js graph visualization and exposes an API
for feeding memories and querying the graph state.

Usage:
    python web/server.py                     # empty mesh
    python web/server.py scenarios/server_migration.json  # preload scenario
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from memorymesh import MemoryMesh
from memorymesh.scenarios import load_scenario_data, run_scenario, print_scenario_result
from memorymesh.simulation import MultiAgentSimulation

mesh = MemoryMesh()
WEB_DIR = Path(__file__).parent


class MeshHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/graph":
            self._json_response(mesh.snapshot_for_viz())
        elif parsed.path == "/api/stats":
            self._json_response(mesh.stats)
        elif parsed.path == "/api/events":
            self._json_response(mesh.event_log)
        elif parsed.path == "/api/impact":
            params = parse_qs(parsed.query)
            memory_id = params.get("id", [None])[0]
            if memory_id:
                self._json_response(mesh.impact_analysis(memory_id))
            else:
                self._json_response({"error": "id required"}, 400)
        elif parsed.path == "/api/history":
            params = parse_qs(parsed.query)
            subject = params.get("subject", [None])[0]
            predicate = params.get("predicate", [None])[0]
            if subject and predicate:
                chain = mesh.history(subject, predicate)
                serializable = []
                for entry in chain:
                    serializable.append({
                        "value": entry["value"],
                        "valid_from": entry["valid_from"].isoformat() if entry["valid_from"] else None,
                        "valid_until": entry["valid_until"].isoformat() if entry["valid_until"] else None,
                        "status": entry["status"],
                        "superseded_by": entry["superseded_by"],
                    })
                self._json_response(serializable)
            else:
                self._json_response({"error": "subject and predicate required"}, 400)
        elif parsed.path == "/api/belief":
            params = parse_qs(parsed.query)
            subject = params.get("subject", [None])[0]
            predicate = params.get("predicate", [None])[0]
            if subject and predicate:
                belief = mesh.current_belief(subject, predicate)
                if belief:
                    self._json_response({
                        "value": belief.node.obj,
                        "content": belief.node.content,
                        "confidence": belief.effective_confidence,
                        "source": belief.node.source,
                        "is_current": belief.is_current,
                    })
                else:
                    self._json_response(None)
            else:
                self._json_response({"error": "subject and predicate required"}, 400)
        else:
            super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        body = self._read_body()

        if parsed.path == "/api/remember":
            kwargs = {}
            for key in ("content", "subject", "predicate", "obj", "source"):
                if key in body:
                    kwargs[key] = body[key]
            if "confidence" in body:
                kwargs["confidence"] = float(body["confidence"])
            if "context" in body:
                kwargs["context"] = body["context"]

            node, conflicts = mesh.remember(**kwargs)
            conflict_data = []
            for c in conflicts:
                conflict_data.append({
                    "resolution": c.resolution.value,
                    "reason": c.reason,
                    "existing_id": c.existing.id,
                    "existing_value": c.existing.obj,
                })
            self._json_response({
                "node": node.to_dict(),
                "conflicts": conflict_data,
            })

        elif parsed.path == "/api/retract":
            memory_id = body.get("memory_id")
            reason = body.get("reason", "")
            success = mesh.retract(memory_id, reason)
            self._json_response({"success": success})

        elif parsed.path == "/api/scenario":
            scenario_path = body.get("path")
            if scenario_path:
                try:
                    data = load_scenario_data(scenario_path)
                    result = run_scenario(mesh, data)
                    steps = []
                    for s in result.steps:
                        steps.append({
                            "step": s.step_index,
                            "action": s.action,
                            "description": s.description,
                            "node": s.node.to_dict() if s.node else None,
                            "conflict_count": len(s.conflicts),
                            "details": s.details,
                        })
                    self._json_response({
                        "name": result.name,
                        "description": result.description,
                        "steps": steps,
                        "stats": result.final_stats,
                    })
                except Exception as e:
                    self._json_response({"error": str(e)}, 500)
            else:
                self._json_response({"error": "path required"}, 400)

        elif parsed.path == "/api/reset":
            mesh.__init__()
            self._json_response({"success": True})

        elif parsed.path == "/api/source_reliability":
            source = body.get("source")
            reliability = body.get("reliability")
            if source and reliability is not None:
                mesh.set_source_reliability(source, float(reliability))
                self._json_response({"success": True})
            else:
                self._json_response({"error": "source and reliability required"}, 400)

        elif parsed.path == "/api/simulate":
            agents = body.get("agents")
            ticks = body.get("ticks", 20)
            seed = body.get("seed")
            sim = MultiAgentSimulation(mesh, agents)
            result = sim.run(ticks=ticks, seed=seed)
            steps = []
            for s in result.steps:
                steps.append({
                    "tick": s.tick,
                    "agent": s.agent,
                    "content": s.content,
                    "subject": s.subject,
                    "predicate": s.predicate,
                    "obj": s.obj,
                    "confidence": s.confidence,
                    "conflicts": s.conflicts,
                })
            self._json_response({
                "name": result.name,
                "agents": result.agents,
                "steps": steps,
                "duration_ms": result.duration_ms,
                "stats": result.final_stats,
            })

        elif parsed.path == "/api/simulate/step":
            agents = body.get("agents")
            tick = body.get("tick", 0)
            sim = MultiAgentSimulation(mesh, agents)
            s = sim.step(tick)
            self._json_response({
                "tick": s.tick,
                "agent": s.agent,
                "content": s.content,
                "subject": s.subject,
                "predicate": s.predicate,
                "obj": s.obj,
                "confidence": s.confidence,
                "conflicts": s.conflicts,
            })
        else:
            self._json_response({"error": "not found"}, 404)

    def _read_body(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}
        return json.loads(self.rfile.read(length))

    def _json_response(self, data, status=200):
        body = json.dumps(data, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def log_message(self, format, *args):
        if "/api/" in str(args[0]):
            super().log_message(format, *args)


def main():
    port = 8765

    if len(sys.argv) > 1:
        scenario_path = sys.argv[1]
        print(f"Loading scenario: {scenario_path}")
        data = load_scenario_data(scenario_path)
        result = run_scenario(mesh, data)
        print_scenario_result(result)

    print(f"\nMemoryMesh visualization running at http://localhost:{port}")
    print(f"Graph has {mesh.graph.node_count} nodes, {mesh.graph.edge_count} edges")
    print("Press Ctrl+C to stop.\n")

    server = HTTPServer(("0.0.0.0", port), MeshHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
        server.shutdown()


if __name__ == "__main__":
    main()
