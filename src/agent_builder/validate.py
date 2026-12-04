"""Graph and policy validation. Invalid specs must not generate."""

from __future__ import annotations

from typing import Any

from .errors import ValidationError
from .kernel.models import NODE_KINDS
from .spec import slug


def validate(spec: dict[str, Any]) -> None:
    problems = list_problems(spec)
    if problems:
        raise ValidationError(problems)


def list_problems(spec: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    name = str(spec.get("name") or "")
    if not name or name != slug(name):
        problems.append("name must be kebab-case")
    if not str(spec.get("goal") or "").strip():
        problems.append("goal is empty")
    if not spec.get("users"):
        problems.append("users is empty")
    if not spec.get("inputs"):
        problems.append("inputs is empty")
    if not spec.get("outputs"):
        problems.append("outputs is empty")
    agents = {str(a.get("name")): a for a in spec.get("agents") or [] if isinstance(a, dict) and a.get("name")}
    if not agents:
        problems.append("agents is empty")
    tools = {str(t.get("name")): t for t in spec.get("tools") or [] if isinstance(t, dict) and t.get("name")}
    for tool_name, tool in tools.items():
        grants = [str(g) for g in (tool.get("grants") or [])]
        if not grants:
            problems.append(f"tool {tool_name!r} has no grants")
        for grant in grants:
            if grant not in agents:
                problems.append(f"tool {tool_name!r} grants unknown agent {grant!r}")
    for agent_name, agent in agents.items():
        for tool_name in agent.get("tools") or []:
            if str(tool_name) not in tools:
                problems.append(f"agent {agent_name!r} lists unknown tool {tool_name!r}")
    flow = spec.get("flow") or {}
    nodes: dict[str, Any] = dict(flow.get("nodes") or {})
    start = str(flow.get("start") or "")
    if not start or start not in nodes:
        problems.append("flow.start is missing or does not name a node")
        return problems
    for node_id, node in nodes.items():
        if not isinstance(node, dict):
            problems.append(f"node {node_id!r} is not an object")
            continue
        kind = str(node.get("kind") or "task")
        if kind not in NODE_KINDS:
            problems.append(f"node {node_id!r} has unknown kind {kind!r}")
            continue
        for ref_key in ("next", "retry", "on_fail", "on_reject"):
            ref = node.get(ref_key)
            if ref and str(ref) not in nodes and str(ref) != "fail":
                problems.append(f"node {node_id!r} {ref_key} points at unknown {ref!r}")
        if kind == "task":
            node_agent = str(node.get("agent") or node_id)
            if node_agent not in agents:
                problems.append(f"task {node_id!r} uses unknown agent {node_agent!r}")
        if kind == "parallel":
            branches = [str(b) for b in (node.get("branches") or node.get("children") or [])]
            if len(branches) < 2:
                problems.append(f"parallel {node_id!r} needs at least two branches")
            for branch in branches:
                if branch not in nodes:
                    problems.append(f"parallel {node_id!r} has unknown branch {branch!r}")
            if str(node.get("join") or "all") not in {"all", "any"}:
                problems.append(f"parallel {node_id!r} join must be all or any")
        if kind == "loop":
            if int(node.get("max_iters") or 0) < 1:
                problems.append(f"loop {node_id!r} must set max_iters >= 1")
            body = node.get("body")
            body_ids = [str(body)] if isinstance(body, str) else [str(x) for x in (body or [])]
            if not body_ids:
                problems.append(f"loop {node_id!r} has no body")
            for body_id in body_ids:
                if body_id not in nodes:
                    problems.append(f"loop {node_id!r} body unknown {body_id!r}")
        if kind == "supervisor":
            workers = [str(w) for w in (node.get("workers") or [])]
            if not workers:
                problems.append(f"supervisor {node_id!r} has no workers")
            if int(node.get("max_dispatch") or 0) < 1:
                problems.append(f"supervisor {node_id!r} must bound max_dispatch")
            node_agent = str(node.get("agent") or node_id)
            if node_agent not in agents:
                problems.append(f"supervisor {node_id!r} uses unknown agent {node_agent!r}")
            for worker in workers:
                if worker not in agents and worker not in nodes:
                    problems.append(f"supervisor {node_id!r} unknown worker {worker!r}")
        if kind == "router":
            routes = node.get("routes") or {}
            if not routes:
                problems.append(f"router {node_id!r} has no routes")
            for dest in routes.values():
                if str(dest) not in nodes:
                    problems.append(f"router {node_id!r} unknown dest {dest!r}")
            if not node.get("agent") and not node.get("state_key"):
                problems.append(f"router {node_id!r} needs agent or state_key")
        if kind == "critic":
            if int(node.get("max_iters") or 0) < 1:
                problems.append(f"critic {node_id!r} must be bounded with max_iters")
            if not node.get("retry"):
                problems.append(f"critic {node_id!r} needs a retry target")
            node_agent = str(node.get("agent") or node_id)
            if node_agent not in agents:
                problems.append(f"critic {node_id!r} uses unknown agent {node_agent!r}")
        if kind == "nested":
            nested = node.get("spec")
            if not isinstance(nested, dict) or not (nested.get("flow") or {}).get("start"):
                problems.append(f"nested {node_id!r} needs an inline spec with flow.start")
        if kind == "human_gate" and not str(node.get("prompt") or "").strip():
            problems.append(f"human_gate {node_id!r} needs a prompt")
    problems.extend(_unbounded_cycles(nodes, start))
    problems.extend(_approval_gates(spec, nodes))
    allow = [str(x) for x in (spec.get("hard_limits") or {}).get("tool_allowlist") or []]
    for tool_name in allow:
        if tool_name not in tools:
            problems.append(f"hard_limits.tool_allowlist names unknown tool {tool_name!r}")
    if not spec.get("done_when"):
        problems.append("done_when is empty")
    limits = spec.get("hard_limits") or {}
    if int(limits.get("max_steps") or 0) < 1:
        problems.append("hard_limits.max_steps must be >= 1")
    if int(limits.get("max_loops") or 0) < 1:
        problems.append("hard_limits.max_loops must be >= 1")
    return problems


def _approval_gates(spec: dict[str, Any], nodes: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    gates = {nid for nid, node in nodes.items() if isinstance(node, dict) and node.get("kind") == "human_gate"}
    required = [a for a in spec.get("approvals") or [] if isinstance(a, dict) and a.get("required", True)]
    if required and not gates:
        problems.append("approvals are required but the flow has no human_gate")
    return problems


def _unbounded_cycles(nodes: dict[str, Any], start: str) -> list[str]:
    """Allow cycles only through bounded critic retry or loop nodes."""
    problems: list[str] = []
    bounded: set[tuple[str, str]] = set()
    for node_id, node in nodes.items():
        if not isinstance(node, dict):
            continue
        if node.get("kind") == "critic" and node.get("retry"):
            bounded.add((node_id, str(node["retry"])))
        if node.get("kind") == "loop":
            body = node.get("body")
            body_ids = [str(body)] if isinstance(body, str) else [str(x) for x in (body or [])]
            for body_id in body_ids:
                bounded.add((node_id, body_id))

    def edges(node_id: str) -> list[str]:
        node = nodes.get(node_id) or {}
        out: list[str] = []
        for key in ("next", "retry", "on_fail", "on_reject"):
            if node.get(key) and str(node[key]) != "fail":
                out.append(str(node[key]))
        out.extend(str(b) for b in (node.get("branches") or node.get("children") or []))
        body = node.get("body")
        if isinstance(body, str):
            out.append(body)
        elif isinstance(body, list):
            out.extend(str(x) for x in body)
        out.extend(str(v) for v in (node.get("routes") or {}).values())
        workers = node.get("workers") or []
        out.extend(str(w) for w in workers if str(w) in nodes)
        return out

    visiting: set[str] = set()
    seen: set[str] = set()

    def walk(node_id: str, stack: list[str]) -> None:
        if node_id in visiting:
            cycle = stack[stack.index(node_id) :] + [node_id]
            pairs = list(zip(cycle, cycle[1:]))
            if not any(pair in bounded or (pair[1], pair[0]) in bounded for pair in pairs):
                # critic retry is bounded even if the back-edge is retry->...->critic
                if not any(nodes.get(n, {}).get("kind") in {"critic", "loop"} for n in cycle):
                    problems.append("unbounded cycle: " + " -> ".join(cycle))
            return
        if node_id in seen or node_id not in nodes:
            return
        visiting.add(node_id)
        stack.append(node_id)
        for nxt in edges(node_id):
            walk(nxt, stack)
        stack.pop()
        visiting.remove(node_id)
        seen.add(node_id)

    walk(start, [])
    return problems
