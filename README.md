# MemoryMesh: Conflict-Aware Long-Term AI Memory

> A memory system for AI agents that handles the messy reality of information: outdated facts, contradictions, unreliable sources, and context-dependent truths.

Instead of naive store-and-retrieve, MemoryMesh determines whether new information should **replace**, **coexist with**, or be **rejected** against existing memories — using a priority chain of context analysis, confidence scoring, and temporal reasoning.

![MemoryMesh Visualization](docs/visualization.png)
*Interactive force-directed graph showing an infrastructure migration scenario — green nodes are active beliefs, amber are superseded, red are retracted. Edges show supersession, contradiction, and support relationships.*

## Architecture

```
                    ┌──────────────┐
                    │  MemoryMesh  │  Unified API
                    └──────┬───────┘
       ┌───────┬───────┼───────┬───────┬──────────┐
       │       │       │       │       │          │
  ┌────┴───┐ ┌─┴──┐ ┌─┴──┐ ┌──┴───┐ ┌─┴──┐ ┌───┴────┐
  │Contra- │ │Temp│ │Prov│ │Retri-│ │Sce-│ │Memory │
  │diction │ │oral│ │ena│ │eval  │ │nari│ │Graph  │
  │Engine  │ │    │ │nce│ │      │ │os  │ │       │
  └────────┘ └────┘ └────┘ └──────┘ └────┘ └───────┘
```

| Component | Purpose |
|---|---|
| **Memory Graph** | Directed graph of memories with typed edges (supersedes, contradicts, supports, depends-on, derived-from) |
| **Contradiction Engine** | Detects conflicts and resolves them via context coexistence, confidence gap, or temporal precedence |
| **Temporal Reasoner** | Tracks validity windows, supports time-travel queries, expires stale memories |
| **Provenance Tracker** | Records source reliability, derivation chains, effective confidence with decay |
| **Context-Aware Retriever** | Retrieves memories weighted by recency, context match, confidence, and corroboration |
| **Belief Propagation** | Cascading invalidation through dependency chains when a memory is retracted or superseded |
| **Conflict Explainer** | Human-readable explanations for every conflict resolution decision |
| **Multi-Agent Simulation** | Concurrent AI agents writing conflicting memories with configurable reliability and error rates |
| **Analytics Dashboard** | Resolution breakdown (donut chart), source reliability (bar chart), belief stability timeline |
| **Scenario Loader** | Replay scripted conflict scenarios from JSON files |
| **Serialization** | JSON export/import for persistence and interoperability |
| **Web Visualizer** | Interactive force-directed graph visualization in the browser |

## Resolution Strategy

When new information conflicts with existing memory, the engine applies these rules in order:

1. **Context check** — different contexts (e.g. frontend vs backend) allow both to coexist
2. **Confidence gap** — if one source is significantly more reliable (>0.3 delta), the stronger one wins
3. **Temporal precedence** — newer information from an equally trusted source supersedes the old
4. **Fallback** — similar confidence, same context, no clear winner: both coexist with a contradiction edge

## Quick Start

```python
from memorymesh import MemoryMesh

mesh = MemoryMesh()

# Configure source trust levels
mesh.set_source_reliability("ops_team", 0.95)
mesh.set_source_reliability("blog_post", 0.4)

# Store a memory
mesh.remember(
    "Server A uses Python 3.10",
    subject="server_a", predicate="python_version", obj="3.10",
    source="ops_team", confidence=0.95,
)

# Later, conflicting information arrives
node, conflicts = mesh.remember(
    "Server A migrated to Python 3.12",
    subject="server_a", predicate="python_version", obj="3.12",
    source="ops_team", confidence=0.98,
)
# -> Automatically supersedes the old memory

# Query current belief
belief = mesh.current_belief("server_a", "python_version")
print(belief.node.obj)  # "3.12"

# View full history
for entry in mesh.history("server_a", "python_version"):
    print(f"{entry['value']} [{entry['status']}]")
# 3.10 [superseded]
# 3.12 [active]
```

## Confidence Decay

Memories can decay over time — old information becomes less trustworthy automatically:

```python
# Enable decay: confidence drops exponentially over time
mesh = MemoryMesh(default_decay_rate=0.001)

node, _ = mesh.remember("Server uses Ubuntu 22.04", ...)
# node.effective_confidence decreases as the memory ages
```

## Scenario Files

Define conflict scenarios in JSON and replay them:

```bash
# Run a built-in scenario
python examples/run_scenario.py scenarios/server_migration.json
python examples/run_scenario.py scenarios/team_knowledge.json
```

Scenario format:
```json
{
  "name": "My Scenario",
  "sources": {"ops_team": 0.95, "rumor": 0.3},
  "steps": [
    {
      "action": "remember",
      "content": "Server A uses Python 3.10",
      "subject": "server_a", "predicate": "python_version", "obj": "3.10",
      "source": "ops_team", "confidence": 0.95, "valid_from": "-30d"
    },
    {
      "action": "query",
      "subject": "server_a", "predicate": "python_version"
    }
  ]
}
```

## Web Visualization

Interactive force-directed graph built with **zero external dependencies** (pure Canvas API) — nodes are color-coded by status, edges show relationships, click any node to inspect its provenance and metadata.

```bash
# Start with an empty mesh
python web/server.py

# Start preloaded with a scenario
python web/server.py scenarios/server_migration.json
```

Then open `http://localhost:8765`. You can:
- Add memories through the sidebar form
- Load built-in scenarios from the Scenarios tab
- Click nodes to see full detail (content, source, confidence, decay, context)
- Retract memories from the detail panel
- View the event log showing all conflict resolutions
- Export the graph as JSON
- Drag nodes, pan, and zoom

## JSON Export/Import

```python
# Save state to disk
mesh.save("memory_snapshot.json")

# Load into a new mesh
mesh2 = MemoryMesh()
mesh2.load("memory_snapshot.json")

# Or get the raw dict
data = mesh.export_json()
```

## Running

```bash
# Run the demo
python examples/demo.py

# Run tests (36 tests)
python -m pytest tests/ -v

# Run a scenario
python examples/run_scenario.py scenarios/server_migration.json

# Start the web visualizer
python web/server.py
```

## Key Features

- **Temporal validity** — memories have `valid_from`/`valid_until` windows; query "what was true at time T?"
- **Source provenance** — per-source reliability scores weight effective confidence
- **Confidence decay** — configurable exponential decay reduces trust in old memories automatically
- **Contradiction detection** — automatic conflict resolution with full audit trail
- **Context awareness** — the same subject can hold different values in different contexts
- **Dependency tracking** — model that memory B depends on memory A
- **Belief propagation** — retract or supersede a memory and its dependents cascade-invalidate automatically
- **Conflict explanations** — every resolution comes with a human-readable narrative explaining *why*
- **Multi-agent simulation** — 4 simulated agents (Ops Lead, Junior Dev, QA, PM) with tunable reliability and error rates
- **Analytics dashboard** — resolution donut chart, source reliability bars, belief stability timeline, conflict rate metrics
- **Retraction** — explicitly mark memories as wrong
- **Evolution chains** — trace how a belief changed over time
- **Scenario replay** — define and replay conflict scenarios from JSON files
- **JSON persistence** — export/import full graph state
- **Interactive visualization** — force-directed graph with color-coded nodes and typed edges
- **Event log** — full audit trail of every store, supersession, rejection, and coexistence

## Project Structure

```
memorymesh/
  __init__.py              # Public API exports
  memory_node.py           # MemoryNode with decay, serialization
  memory_graph.py          # Directed graph with typed edges
  contradiction_engine.py  # Conflict detection and resolution
  temporal.py              # Time-travel queries, expiration
  provenance.py            # Source tracking, derivation chains
  retrieval.py             # Context-aware ranked retrieval
  propagation.py           # Cascade invalidation through dependency chains
  explainer.py             # Human-readable conflict explanations
  simulation.py            # Multi-agent simulation engine
  mesh.py                  # Unified facade
  serialization.py         # JSON export/import
  scenarios.py             # Scenario loader and runner
scenarios/
  server_migration.json    # Infrastructure migration scenario
  team_knowledge.json      # Team knowledge conflicts scenario
web/
  server.py                # HTTP server with REST API
  index.html               # Interactive graph visualization
tests/
  test_memorymesh.py       # Core system tests (22)
  test_new_features.py     # Decay, serialization, scenario tests (14)
  test_advanced_features.py # Propagation, explainer, simulation, analytics tests (19)
examples/
  demo.py                  # Terminal demo with 6 conflict scenarios
  run_scenario.py          # CLI scenario runner
```

## Requirements

Python 3.10+. No external dependencies for the core library.

## License

MIT
