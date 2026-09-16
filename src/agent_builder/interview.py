"""Interview completeness: refuse until every spec field is actually answered."""

from __future__ import annotations

from typing import Any

from .spec import SPEC_FIELDS

FIELD_PROMPTS = {
    "name": "Name: kebab-case identifier for the generated agent (example: research-brief).",
    "goal": "Goal: one concrete sentence for what the agent must accomplish.",
    "users": "Users: who uses it, and in what situation.",
    "inputs": "Inputs: each named input, its type, required/optional, and meaning.",
    "outputs": "Outputs: each named output, its type, and what 'good' looks like.",
    "agents": "Agents: every worker's name and job. Do not hide a role inside another.",
    "tools": "Tools: explicit grants only. Name each tool and which agent may use it. If there are no tools, say none.",
    "flow": "Flow: ordered graph (series, fan-out/join, supervisor, critic loop, router, human gate, nested). Name every hop.",
    "approvals": "Approvals: where a human must say yes, and what happens on no. If none, say none.",
    "hard_limits": "Hard limits: max_steps, max_loops, and the tool allowlist (or none).",
    "done_when": "Done when: measurable exit conditions, not vibes.",
}


def _present(spec: dict[str, Any]) -> set[str]:
    declared = {str(x) for x in (spec.get("present") or [])}
    if declared:
        return declared
    # Fall back to non-empty canonical fields when present was not tracked.
    found: set[str] = set()
    for key in SPEC_FIELDS:
        value = spec.get(key)
        if key == "flow":
            if isinstance(value, dict) and value.get("start") and value.get("nodes"):
                found.add(key)
        elif key in {"tools", "approvals"}:
            continue
        elif value:
            found.add(key)
    return found


def find_gaps(spec: dict[str, Any]) -> list[str]:
    present = _present(spec)
    gaps: list[str] = []

    def need(field: str, ok: bool) -> None:
        if field not in present or not ok:
            gaps.append(FIELD_PROMPTS[field])

    need("name", bool(str(spec.get("name") or "").strip()))
    need("goal", len(str(spec.get("goal") or "").strip()) >= 8)
    need("users", bool(spec.get("users")))
    need("inputs", bool(spec.get("inputs")))
    need("outputs", bool(spec.get("outputs")))
    need("agents", bool(spec.get("agents")))
    tools_ok = "tools" in present
    need("tools", tools_ok)
    flow = spec.get("flow") or {}
    need("flow", bool(isinstance(flow, dict) and flow.get("start") and flow.get("nodes")))
    approvals_ok = "approvals" in present
    need("approvals", approvals_ok)
    limits = spec.get("hard_limits") or {}
    need(
        "hard_limits",
        "hard_limits" in present and int(limits.get("max_steps") or 0) >= 1 and int(limits.get("max_loops") or 0) >= 1,
    )
    need("done_when", bool(spec.get("done_when")))

    for agent in spec.get("agents") or []:
        if isinstance(agent, dict) and not str(agent.get("job") or "").strip():
            gaps.append(f"Agents: {agent.get('name')!r} has no job description.")
    for tool in spec.get("tools") or []:
        if isinstance(tool, dict) and not (tool.get("grants") or []):
            gaps.append(
                f"Tools: {tool.get('name')!r} has no grants. Name the agent(s) allowed to use it, or remove the tool."
            )
    return gaps


def refuse_message(gaps: list[str]) -> str:
    lines = [
        "REFUSING TO GENERATE.",
        "",
        "The picture is still incomplete. I will not invent the missing pieces.",
        "",
        "Missing:",
    ]
    for gap in gaps:
        lines.append(f"- {gap}")
    lines.extend(["", "Answer every missing item, then I will generate."])
    return "\n".join(lines)
