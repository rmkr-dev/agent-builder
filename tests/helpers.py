from __future__ import annotations

from typing import Any

from agent_builder.spec import SPEC_FIELDS


def present_all(spec: dict[str, Any]) -> dict[str, Any]:
    spec = dict(spec)
    spec["present"] = list(SPEC_FIELDS)
    return spec


def spec_with_flow(nodes: dict[str, Any], start: str, **kwargs: Any) -> dict[str, Any]:
    agents = kwargs.pop("agents", [{"name": nid, "job": f"do {nid}", "tools": []} for nid, node in nodes.items() if node.get("kind") in {"task", "critic", "supervisor", "router"} and node.get("agent")])
    spec = {
        "name": kwargs.pop("name", "demo-agent"),
        "goal": kwargs.pop("goal", "Demonstrate a real graph walk with measurable output."),
        "users": kwargs.pop("users", ["testers"]),
        "inputs": kwargs.pop("inputs", [{"name": "topic", "type": "string", "required": True, "description": "topic"}]),
        "outputs": kwargs.pop("outputs", [{"name": "result", "type": "any", "required": True, "description": "result"}]),
        "agents": agents,
        "tools": kwargs.pop("tools", []),
        "flow": {"start": start, "nodes": nodes},
        "approvals": kwargs.pop("approvals", []),
        "hard_limits": kwargs.pop("hard_limits", {"max_steps": 40, "max_loops": 5, "tool_allowlist": []}),
        "done_when": kwargs.pop("done_when", ["the graph finished"]),
        "present": list(SPEC_FIELDS),
    }
    spec.update(kwargs)
    return spec
