"""Adapters the kernel calls. Tests use scripted implementations; no live model."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol


class AgentAdapter(Protocol):
    def invoke(
        self,
        *,
        agent: str,
        job: str,
        payload: dict[str, Any],
        tools: list[str],
        state: dict[str, Any],
    ) -> dict[str, Any]: ...


class ToolAdapter(Protocol):
    def call(self, *, name: str, payload: dict[str, Any]) -> dict[str, Any]: ...


class HumanAdapter(Protocol):
    def gate(
        self,
        *,
        node_id: str,
        prompt: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]: ...


class EchoAgentAdapter:
    """Deterministic stand-in used by generated tests (no live model)."""

    def invoke(
        self,
        *,
        agent: str,
        job: str,
        payload: dict[str, Any],
        tools: list[str],
        state: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "output": f"{agent}-ok",
            "pass": True,
            "passed": True,
            "score": 5,
            "route": "default",
            "halt": True,
        }


class ScriptedAgentAdapter:
    """Replay a list of dicts or callables per agent name."""

    def __init__(self, scripts: dict[str, list[Any]]):
        self.scripts = scripts
        self.calls: dict[str, int] = defaultdict(int)

    def invoke(
        self,
        *,
        agent: str,
        job: str,
        payload: dict[str, Any],
        tools: list[str],
        state: dict[str, Any],
    ) -> dict[str, Any]:
        if agent not in self.scripts:
            raise KeyError(f"no script for agent {agent!r}")
        seq = self.scripts[agent]
        index = self.calls[agent]
        self.calls[agent] += 1
        item = seq[index] if index < len(seq) else seq[-1]
        if callable(item):
            result = item(payload, state, tools)
        else:
            result = dict(item)
        result.setdefault("agent", agent)
        result.setdefault("job", job)
        return result


class RegistryTools:
    def __init__(self, fns: dict[str, Callable[..., Any]] | None = None):
        self.fns = dict(fns or {})

    def call(self, *, name: str, payload: dict[str, Any]) -> dict[str, Any]:
        if name not in self.fns:
            raise KeyError(f"unknown tool {name!r}")
        result = self.fns[name](payload)
        if isinstance(result, dict):
            return result
        return {"result": result}


class AutoApprove:
    def gate(self, *, node_id: str, prompt: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"approved": True, "comment": "auto-approve", "node_id": node_id, "prompt": prompt}


class AutoReject:
    def gate(self, *, node_id: str, prompt: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"approved": False, "comment": "auto-reject", "node_id": node_id, "prompt": prompt}


class ScriptedHuman:
    def __init__(self, answers: list[dict[str, Any]]):
        self.answers = list(answers)
        self.index = 0

    def gate(self, *, node_id: str, prompt: str, payload: dict[str, Any]) -> dict[str, Any]:
        if self.index >= len(self.answers):
            answer = dict(self.answers[-1])
        else:
            answer = dict(self.answers[self.index])
        self.index += 1
        answer.setdefault("node_id", node_id)
        answer.setdefault("prompt", prompt)
        return answer


@dataclass
class Adapters:
    agents: AgentAdapter
    tools: ToolAdapter = field(default_factory=RegistryTools)
    human: HumanAdapter = field(default_factory=AutoApprove)
