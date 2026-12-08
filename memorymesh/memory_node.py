"""Memory node: the fundamental unit of information in MemoryMesh."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class MemoryStatus(Enum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    CONTRADICTED = "contradicted"
    EXPIRED = "expired"
    RETRACTED = "retracted"


@dataclass
class MemoryNode:
    content: str
    subject: str
    predicate: str
    obj: str

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    valid_from: datetime | None = None
    valid_until: datetime | None = None
    source: str = "unknown"
    confidence: float = 1.0
    context: dict[str, Any] = field(default_factory=dict)
    status: MemoryStatus = MemoryStatus.ACTIVE
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.valid_from is None:
            self.valid_from = self.created_at
        self.confidence = max(0.0, min(1.0, self.confidence))

    @property
    def is_currently_valid(self) -> bool:
        now = datetime.now(timezone.utc)
        if self.status != MemoryStatus.ACTIVE:
            return False
        if self.valid_until and now > self.valid_until:
            return False
        return self.valid_from is not None and now >= self.valid_from

    @property
    def triple(self) -> tuple[str, str, str]:
        return (self.subject, self.predicate, self.obj)

    def supersede(self, reason: str = "") -> None:
        self.status = MemoryStatus.SUPERSEDED
        self.metadata["superseded_reason"] = reason
        self.metadata["superseded_at"] = datetime.now(timezone.utc).isoformat()

    def contradict(self, by_id: str, reason: str = "") -> None:
        self.status = MemoryStatus.CONTRADICTED
        self.metadata["contradicted_by"] = by_id
        self.metadata["contradiction_reason"] = reason

    def retract(self, reason: str = "") -> None:
        self.status = MemoryStatus.RETRACTED
        self.metadata["retracted_reason"] = reason
        self.metadata["retracted_at"] = datetime.now(timezone.utc).isoformat()

    def __repr__(self) -> str:
        return (
            f"MemoryNode('{self.subject} {self.predicate} {self.obj}', "
            f"status={self.status.value}, confidence={self.confidence:.2f})"
        )
