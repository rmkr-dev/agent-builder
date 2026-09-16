"""Shared dataclasses for the graph runner."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


NODE_KINDS = (
    "task",
    "parallel",
    "loop",
    "supervisor",
    "router",
    "human_gate",
    "nested",
    "critic",
)


@dataclass
class TraceEvent:
    step: int
    node_id: str
    kind: str
    event: str
    payload: dict[str, Any] = field(default_factory=dict)
    ts: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "step": self.step,
            "node_id": self.node_id,
            "kind": self.kind,
            "event": self.event,
            "payload": self.payload,
            "ts": self.ts,
        }


@dataclass
class RunResult:
    ok: bool
    output: Any
    state: dict[str, Any]
    traces: list[TraceEvent]
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "output": self.output,
            "state": self.state,
            "traces": [t.to_dict() for t in self.traces],
            "error": self.error,
        }
