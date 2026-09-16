"""Append-only traces. Guardrails and hosts must never skip this log."""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any

from .models import TraceEvent


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class TraceLog:
    def __init__(self) -> None:
        self._events: list[TraceEvent] = []
        self._lock = threading.Lock()

    def record(
        self,
        step: int,
        node_id: str,
        kind: str,
        event: str,
        payload: dict[str, Any] | None = None,
    ) -> TraceEvent:
        item = TraceEvent(
            step=step,
            node_id=node_id,
            kind=kind,
            event=event,
            payload=dict(payload or {}),
            ts=_now(),
        )
        with self._lock:
            self._events.append(item)
        return item

    @property
    def events(self) -> list[TraceEvent]:
        with self._lock:
            return list(self._events)

    def node_ids_in_order(self) -> list[str]:
        out: list[str] = []
        for event in self.events:
            if event.event == "enter" and event.node_id not in out:
                out.append(event.node_id)
        return out
