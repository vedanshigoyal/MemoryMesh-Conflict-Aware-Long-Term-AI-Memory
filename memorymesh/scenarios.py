"""Scenario loader: replay scripted conflict scenarios from YAML or JSON files."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, TYPE_CHECKING

from memorymesh.memory_node import MemoryNode
from memorymesh.contradiction_engine import Contradiction

if TYPE_CHECKING:
    from memorymesh.mesh import MemoryMesh


@dataclass
class StepResult:
    step_index: int
    action: str
    node: MemoryNode | None
    conflicts: list[Contradiction]
    description: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class ScenarioResult:
    name: str
    description: str
    steps: list[StepResult]
    final_stats: dict[str, Any]


def _parse_time_offset(offset_str: str) -> datetime:
    now = datetime.now(timezone.utc)
    if offset_str.startswith("-"):
        value = offset_str[1:]
    else:
        value = offset_str

    if value.endswith("d"):
        delta = timedelta(days=float(value[:-1]))
    elif value.endswith("h"):
        delta = timedelta(hours=float(value[:-1]))
    elif value.endswith("m"):
        delta = timedelta(minutes=float(value[:-1]))
    else:
        return datetime.fromisoformat(offset_str)

    if offset_str.startswith("-"):
        return now - delta
    return now + delta


def _load_yaml(path: Path) -> dict:
    try:
        import yaml
        return yaml.safe_load(path.read_text())
    except ImportError:
        raise ImportError(
            "PyYAML is required for YAML scenario files. "
            "Install it with: pip install pyyaml"
        )


def load_scenario_data(path: str | Path) -> dict:
    path = Path(path)
    text = path.read_text()
    if path.suffix in (".yaml", ".yml"):
        return _load_yaml(path)
    return json.loads(text)


def run_scenario(mesh: MemoryMesh, scenario_data: dict) -> ScenarioResult:
    name = scenario_data.get("name", "Unnamed Scenario")
    description = scenario_data.get("description", "")
    results: list[StepResult] = []

    for source_name, reliability in scenario_data.get("sources", {}).items():
        mesh.set_source_reliability(source_name, reliability)

    for i, step in enumerate(scenario_data.get("steps", [])):
        result = _execute_step(mesh, i, step)
        results.append(result)

    return ScenarioResult(
        name=name,
        description=description,
        steps=results,
        final_stats=mesh.stats,
    )


def _execute_step(mesh: MemoryMesh, index: int, step: dict) -> StepResult:
    action = step.get("action", "remember")

    if action == "remember":
        return _step_remember(mesh, index, step)
    elif action == "retract":
        return _step_retract(mesh, index, step)
    elif action == "query":
        return _step_query(mesh, index, step)
    elif action == "add_support":
        return _step_add_support(mesh, index, step)
    elif action == "add_dependency":
        return _step_add_dependency(mesh, index, step)
    else:
        return StepResult(
            step_index=index,
            action=action,
            node=None,
            conflicts=[],
            description=f"Unknown action: {action}",
        )


def _step_remember(mesh: MemoryMesh, index: int, step: dict) -> StepResult:
    kwargs: dict[str, Any] = {
        "content": step["content"],
        "subject": step["subject"],
        "predicate": step["predicate"],
        "obj": step["obj"],
    }
    if "source" in step:
        kwargs["source"] = step["source"]
    if "confidence" in step:
        kwargs["confidence"] = step["confidence"]
    if "context" in step:
        kwargs["context"] = step["context"]
    if "valid_from" in step:
        kwargs["valid_from"] = _parse_time_offset(step["valid_from"])
    if "valid_until" in step:
        kwargs["valid_until"] = _parse_time_offset(step["valid_until"])
    if "metadata" in step:
        kwargs["metadata"] = step["metadata"]

    node, conflicts = mesh.remember(**kwargs)

    desc = step.get("description", f"Remember: {step['content']}")
    conflict_details = []
    for c in conflicts:
        conflict_details.append({
            "resolution": c.resolution.value,
            "reason": c.reason,
            "existing_value": c.existing.obj,
            "incoming_value": c.incoming.obj,
        })

    return StepResult(
        step_index=index,
        action="remember",
        node=node,
        conflicts=conflicts,
        description=desc,
        details={"conflicts": conflict_details},
    )


def _step_retract(mesh: MemoryMesh, index: int, step: dict) -> StepResult:
    subject = step.get("subject")
    predicate = step.get("predicate")
    reason = step.get("reason", "")

    nodes = mesh.graph.find_by_triple(subject=subject, predicate=predicate)
    active = [n for n in nodes if n.status.value == "active"]
    retracted = []
    for node in active:
        mesh.retract(node.id, reason)
        retracted.append(node)

    return StepResult(
        step_index=index,
        action="retract",
        node=retracted[0] if retracted else None,
        conflicts=[],
        description=step.get("description", f"Retract: {subject}.{predicate}"),
        details={"retracted_count": len(retracted)},
    )


def _step_query(mesh: MemoryMesh, index: int, step: dict) -> StepResult:
    results = mesh.recall(
        subject=step.get("subject"),
        predicate=step.get("predicate"),
        include_historical=step.get("include_historical", False),
    )
    beliefs = []
    for r in results:
        beliefs.append({
            "content": r.node.content,
            "value": r.node.obj,
            "status": r.node.status.value,
            "confidence": r.effective_confidence,
            "is_current": r.is_current,
        })

    return StepResult(
        step_index=index,
        action="query",
        node=results[0].node if results else None,
        conflicts=[],
        description=step.get("description", f"Query: {step.get('subject')}.{step.get('predicate')}"),
        details={"results": beliefs},
    )


def _step_add_support(mesh: MemoryMesh, index: int, step: dict) -> StepResult:
    mesh.add_support(step["supporter_id"], step["supported_id"])
    return StepResult(
        step_index=index, action="add_support", node=None, conflicts=[],
        description=step.get("description", "Add support edge"),
    )


def _step_add_dependency(mesh: MemoryMesh, index: int, step: dict) -> StepResult:
    mesh.add_dependency(step["dependent_id"], step["dependency_id"])
    return StepResult(
        step_index=index, action="add_dependency", node=None, conflicts=[],
        description=step.get("description", "Add dependency edge"),
    )


def print_scenario_result(result: ScenarioResult) -> None:
    print(f"\n{'=' * 60}")
    print(f"  Scenario: {result.name}")
    print(f"  {result.description}")
    print(f"{'=' * 60}")

    for step in result.steps:
        print(f"\n  Step {step.step_index + 1}: {step.description}")
        print(f"  Action: {step.action}")

        if step.node:
            print(f"  Node: {step.node.content} [{step.node.status.value}]")

        if step.conflicts:
            for c in step.conflicts:
                print(f"    Conflict: {c.resolution.value} - {c.reason}")

        if step.details.get("results"):
            for belief in step.details["results"]:
                current = "CURRENT" if belief["is_current"] else "historical"
                print(f"    -> {belief['value']} [{belief['status']}] "
                      f"confidence={belief['confidence']:.2f} ({current})")

    print(f"\n  Final stats: {result.final_stats}")
