# MemoryMesh: Conflict-Aware Long-Term AI Memory

A memory system for AI agents that handles the messy reality of information: outdated facts, contradictions, unreliable sources, and context-dependent truths.

Instead of naive store-and-retrieve, MemoryMesh determines whether new information should **replace**, **modify**, **coexist with**, or **reject** existing memories.

## Architecture

```
                    ┌──────────────┐
                    │  MemoryMesh  │  Unified API
                    └──────┬───────┘
           ┌───────┬───────┼───────┬──────────┐
           │       │       │       │          │
      ┌────┴───┐ ┌─┴──┐ ┌─┴──┐ ┌──┴───┐ ┌───┴────┐
      │Contra- │ │Temp│ │Prov│ │Retri-│ │Memory │
      │diction │ │oral│ │ena│ │eval  │ │Graph  │
      │Engine  │ │    │ │nce│ │      │ │       │
      └────────┘ └────┘ └────┘ └──────┘ └───────┘
```

| Component | Purpose |
|---|---|
| **Memory Graph** | Directed graph of memories with typed edges (supersedes, contradicts, supports, depends-on, derived-from) |
| **Contradiction Engine** | Detects conflicts and resolves them via temporal precedence, confidence comparison, or contextual coexistence |
| **Temporal Reasoner** | Tracks validity windows, supports "time travel" queries, expires stale memories |
| **Provenance Tracker** | Records source reliability, derivation chains, effective confidence |
| **Context-Aware Retriever** | Retrieves memories weighted by recency, context match, confidence, and corroboration |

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

## Running

```bash
# Run the demo
python examples/demo.py

# Run tests
python -m pytest tests/ -v
```

## Key Features

- **Temporal validity** — memories have `valid_from`/`valid_until` windows; query "what was true at time T?"
- **Source provenance** — per-source reliability scores weight effective confidence
- **Contradiction detection** — automatic conflict resolution with full audit trail
- **Context awareness** — the same subject can hold different values in different contexts
- **Dependency tracking** — model that memory B depends on memory A
- **Retraction** — explicitly mark memories as wrong
- **Evolution chains** — trace how a belief changed over time

## Requirements

Python 3.10+. No external dependencies.
