"""Memory node: the fundamental unit of information in MemoryMesh."""

from __future__ import annotations

import math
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
    decay_rate: float = 0.0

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
    def effective_confidence(self) -> float:
        if self.decay_rate <= 0:
            return self.confidence
        now = datetime.now(timezone.utc)
        age_hours = (now - (self.valid_from or self.created_at)).total_seconds() / 3600
        return self.confidence * math.exp(-self.decay_rate * age_hours)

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

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "content": self.content,
            "subject": self.subject,
            "predicate": self.predicate,
            "obj": self.obj,
            "created_at": self.created_at.isoformat(),
            "valid_from": self.valid_from.isoformat() if self.valid_from else None,
            "valid_until": self.valid_until.isoformat() if self.valid_until else None,
            "source": self.source,
            "confidence": self.confidence,
            "effective_confidence": self.effective_confidence,
            "decay_rate": self.decay_rate,
            "context": self.context,
            "status": self.status.value,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MemoryNode:
        def parse_dt(val: str | None) -> datetime | None:
            if val is None:
                return None
            return datetime.fromisoformat(val)

        return cls(
            id=data["id"],
            content=data["content"],
            subject=data["subject"],
            predicate=data["predicate"],
            obj=data["obj"],
            created_at=parse_dt(data["created_at"]) or datetime.now(timezone.utc),
            valid_from=parse_dt(data.get("valid_from")),
            valid_until=parse_dt(data.get("valid_until")),
            source=data.get("source", "unknown"),
            confidence=data.get("confidence", 1.0),
            decay_rate=data.get("decay_rate", 0.0),
            context=data.get("context", {}),
            status=MemoryStatus(data.get("status", "active")),
            metadata=data.get("metadata", {}),
        )

    def __repr__(self) -> str:
        return (
            f"MemoryNode('{self.subject} {self.predicate} {self.obj}', "
            f"status={self.status.value}, confidence={self.confidence:.2f})"
        )
