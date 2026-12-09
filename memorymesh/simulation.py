"""Multi-agent simulation: concurrent agents writing conflicting memories."""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from memorymesh.memory_node import MemoryNode
from memorymesh.contradiction_engine import Contradiction


@dataclass
class AgentConfig:
    name: str
    source: str
    reliability: float
    knowledge_domain: list[str] = field(default_factory=list)
    confidence_range: tuple[float, float] = (0.6, 0.95)
    error_rate: float = 0.1


@dataclass
class SimulationStep:
    tick: int
    agent: str
    action: str
    content: str
    subject: str
    predicate: str
    obj: str
    confidence: float
    node_id: str | None = None
    conflicts: list[dict[str, Any]] = field(default_factory=list)
    explanation: str = ""


@dataclass
class SimulationResult:
    name: str
    agents: list[str]
    steps: list[SimulationStep]
    duration_ms: float
    final_stats: dict[str, Any]


AGENT_PRESETS: dict[str, AgentConfig] = {
    "ops_lead": AgentConfig(
        name="Ops Lead",
        source="ops_lead",
        reliability=0.95,
        knowledge_domain=["infrastructure", "deployment", "monitoring"],
        confidence_range=(0.85, 0.99),
        error_rate=0.05,
    ),
    "junior_dev": AgentConfig(
        name="Junior Dev",
        source="junior_dev",
        reliability=0.55,
        knowledge_domain=["code", "frameworks", "bugs"],
        confidence_range=(0.5, 0.8),
        error_rate=0.25,
    ),
    "qa_engineer": AgentConfig(
        name="QA Engineer",
        source="qa_engineer",
        reliability=0.80,
        knowledge_domain=["testing", "bugs", "performance"],
        confidence_range=(0.7, 0.9),
        error_rate=0.1,
    ),
    "product_manager": AgentConfig(
        name="Product Manager",
        source="product_manager",
        reliability=0.70,
        knowledge_domain=["features", "requirements", "timeline"],
        confidence_range=(0.6, 0.85),
        error_rate=0.15,
    ),
}


KNOWLEDGE_TOPICS = {
    "infrastructure": [
        ("database", "engine", ["postgresql_15", "postgresql_16", "mysql_8", "mongodb_7"]),
        ("database", "host", ["db-primary.internal", "db-01.cloud", "rds-prod.aws"]),
        ("api_server", "framework", ["fastapi", "flask", "django", "express"]),
        ("api_server", "python_version", ["3.10", "3.11", "3.12", "3.13"]),
        ("cache", "engine", ["redis_7", "memcached", "redis_6"]),
        ("loadbalancer", "type", ["nginx", "haproxy", "aws_alb"]),
    ],
    "deployment": [
        ("api_server", "region", ["us-east-1", "us-west-2", "eu-west-1"]),
        ("api_server", "instance_type", ["t3.large", "m5.xlarge", "c5.2xlarge"]),
        ("database", "replicas", ["1", "2", "3"]),
        ("deployment", "strategy", ["blue_green", "rolling", "canary"]),
    ],
    "monitoring": [
        ("api_server", "latency_p99", ["45ms", "120ms", "200ms", "80ms"]),
        ("api_server", "uptime", ["99.9%", "99.95%", "99.99%"]),
        ("database", "query_time_avg", ["12ms", "25ms", "50ms"]),
    ],
    "code": [
        ("api_server", "framework", ["fastapi", "flask", "django"]),
        ("frontend", "framework", ["react", "vue", "svelte", "nextjs"]),
        ("frontend", "bundler", ["webpack", "vite", "esbuild"]),
        ("api_server", "auth_method", ["jwt", "oauth2", "session_cookies"]),
    ],
    "frameworks": [
        ("frontend", "css_framework", ["tailwind", "bootstrap", "styled_components"]),
        ("api_server", "orm", ["sqlalchemy", "django_orm", "prisma"]),
        ("testing", "framework", ["pytest", "jest", "vitest"]),
    ],
    "bugs": [
        ("api_server", "known_bug", ["memory_leak", "race_condition", "none", "timeout_issue"]),
        ("frontend", "known_bug", ["hydration_error", "none", "layout_shift"]),
    ],
    "testing": [
        ("api_server", "test_coverage", ["45%", "72%", "88%", "95%"]),
        ("frontend", "test_coverage", ["30%", "55%", "80%"]),
        ("api_server", "load_test_rps", ["500", "1000", "2000", "5000"]),
    ],
    "performance": [
        ("api_server", "latency_p99", ["45ms", "120ms", "200ms"]),
        ("frontend", "lighthouse_score", ["72", "85", "92", "98"]),
        ("database", "connections_peak", ["50", "100", "200"]),
    ],
    "features": [
        ("product", "next_release", ["v2.1", "v2.5", "v3.0"]),
        ("product", "priority_feature", ["search", "notifications", "dashboard", "auth_revamp"]),
    ],
    "requirements": [
        ("product", "min_uptime", ["99.9%", "99.95%", "99.99%"]),
        ("api_server", "max_latency", ["100ms", "200ms", "500ms"]),
    ],
    "timeline": [
        ("product", "launch_date", ["Q1_2026", "Q2_2026", "Q3_2026"]),
        ("migration", "deadline", ["march_2026", "june_2026", "september_2026"]),
    ],
}


class MultiAgentSimulation:
    """Simulates multiple AI agents writing conflicting memories."""

    def __init__(self, mesh, agents: list[str] | None = None) -> None:
        self.mesh = mesh
        self.agents: list[AgentConfig] = []
        agent_names = agents or ["ops_lead", "junior_dev", "qa_engineer", "product_manager"]
        for name in agent_names:
            if name in AGENT_PRESETS:
                self.agents.append(AGENT_PRESETS[name])

        for agent in self.agents:
            self.mesh.set_source_reliability(agent.source, agent.reliability)

    def run(self, ticks: int = 20, seed: int | None = None) -> SimulationResult:
        if seed is not None:
            random.seed(seed)

        start = time.monotonic()
        steps: list[SimulationStep] = []

        for tick in range(ticks):
            agent = random.choice(self.agents)
            step = self._agent_act(agent, tick)
            steps.append(step)

        duration = (time.monotonic() - start) * 1000

        return SimulationResult(
            name="Multi-Agent Knowledge Conflict",
            agents=[a.name for a in self.agents],
            steps=steps,
            duration_ms=round(duration, 2),
            final_stats=self.mesh.stats,
        )

    def step(self, tick: int = 0) -> SimulationStep:
        agent = random.choice(self.agents)
        return self._agent_act(agent, tick)

    def _agent_act(self, agent: AgentConfig, tick: int) -> SimulationStep:
        domain = random.choice(agent.knowledge_domain) if agent.knowledge_domain else "infrastructure"
        topics = KNOWLEDGE_TOPICS.get(domain, KNOWLEDGE_TOPICS["infrastructure"])
        subject, predicate, values = random.choice(topics)

        is_error = random.random() < agent.error_rate
        if is_error:
            value = random.choice(values)
        else:
            value = values[0]

        confidence = random.uniform(*agent.confidence_range)
        confidence = round(confidence, 2)

        context = {}
        if random.random() < 0.3:
            context = random.choice([
                {"environment": "production"},
                {"environment": "staging"},
                {"environment": "development"},
            ])

        hours_offset = random.uniform(0, 48)
        valid_from = datetime.now(timezone.utc) - timedelta(hours=hours_offset)

        content = f"{agent.name} reports: {subject} {predicate} is {value}"

        node, conflicts = self.mesh.remember(
            content=content,
            subject=subject,
            predicate=predicate,
            obj=value,
            source=agent.source,
            confidence=confidence,
            context=context,
            valid_from=valid_from,
        )

        conflict_data = []
        for c in conflicts:
            conflict_data.append({
                "resolution": c.resolution.value,
                "reason": c.reason,
                "existing_value": c.existing.obj,
                "existing_source": c.existing.source,
            })

        return SimulationStep(
            tick=tick,
            agent=agent.name,
            action="remember",
            content=content,
            subject=subject,
            predicate=predicate,
            obj=value,
            confidence=confidence,
            node_id=node.id,
            conflicts=conflict_data,
        )
