"""Canonical agent spec. Markdown and YAML both compile here."""

from __future__ import annotations

import json
import re
from typing import Any

from .errors import SpecError

SPEC_FIELDS = (
    "name",
    "goal",
    "users",
    "inputs",
    "outputs",
    "agents",
    "tools",
    "flow",
    "approvals",
    "hard_limits",
    "done_when",
)

NONE_TOKENS = {"none", "n/a", "na", "no", "nil", "-", "—", "not applicable"}

_SLUG_RE = re.compile(r"[^a-z0-9_-]+")


def slug(value: str) -> str:
    text = re.sub(r"\s+", "-", (value or "").strip().lower())
    text = _SLUG_RE.sub("", text)
    text = re.sub(r"-{2,}", "-", text).strip("-_")
    return text or "agent"


def is_none_text(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, list) and len(value) == 0:
        return True
    if isinstance(value, dict) and not value:
        return True
    if isinstance(value, str) and value.strip().lower() in NONE_TOKENS:
        return True
    return False


def _string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        if is_none_text(value):
            return []
        parts = re.split(r"[\n,;]+", value)
        return [p.strip(" -*\t") for p in parts if p.strip(" -*\t")]
    if isinstance(value, list):
        out: list[str] = []
        for item in value:
            if isinstance(item, dict):
                text = item.get("name") or item.get("text") or item.get("job")
                if text:
                    out.append(str(text).strip())
            else:
                text = str(item).strip(" -*\t")
                if text and not is_none_text(text):
                    out.append(text)
        return out
    return [str(value)]


def _field(item: Any) -> dict[str, Any] | None:
    if item is None or is_none_text(item):
        return None
    if isinstance(item, str):
        return {"name": slug(item) if " " not in item else item.strip(), "type": "any", "required": True, "description": item.strip()}
    if not isinstance(item, dict):
        return {"name": slug(str(item)), "type": "any", "required": True}
    name = str(item.get("name") or item.get("id") or "").strip()
    if not name:
        return None
    return {
        "name": name,
        "type": str(item.get("type") or item.get("schema") or "any"),
        "required": bool(item.get("required", True)),
        "description": str(item.get("description") or item.get("job") or "").strip(),
    }


def _fields(value: Any) -> list[dict[str, Any]]:
    if is_none_text(value):
        return []
    if isinstance(value, dict) and "name" not in value:
        out = []
        for key, meta in value.items():
            if isinstance(meta, dict):
                row = {"name": str(key), **meta}
            else:
                row = {"name": str(key), "description": str(meta)}
            parsed = _field(row)
            if parsed:
                out.append(parsed)
        return out
    items = value if isinstance(value, list) else [value]
    out = []
    for item in items:
        parsed = _field(item)
        if parsed:
            out.append(parsed)
    return out


def _agents(value: Any) -> list[dict[str, Any]]:
    if is_none_text(value):
        return []
    items = value if isinstance(value, list) else [value]
    out: list[dict[str, Any]] = []
    for item in items:
        if isinstance(item, str):
            if ":" in item:
                name, job = item.split(":", 1)
            else:
                name, job = item, ""
            out.append({"name": slug(name), "job": job.strip(), "tools": []})
            continue
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or item.get("id") or "").strip()
        if not name:
            continue
        tools = item.get("tools") or item.get("grants") or []
        out.append(
            {
                "name": slug(name) if name == slug(name) else name,
                "job": str(item.get("job") or item.get("description") or item.get("role") or "").strip(),
                "tools": [str(t) for t in tools] if isinstance(tools, list) else _string_list(tools),
            }
        )
    return out


def _tools(value: Any) -> list[dict[str, Any]]:
    if is_none_text(value):
        return []
    items = value if isinstance(value, list) else [value]
    out: list[dict[str, Any]] = []
    for item in items:
        if isinstance(item, str):
            if is_none_text(item):
                continue
            name, _, rest = item.partition(":")
            out.append({"name": slug(name), "description": rest.strip(), "grants": []})
            continue
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or item.get("id") or "").strip()
        if not name:
            continue
        grants = item.get("grants") or item.get("agents") or []
        out.append(
            {
                "name": str(name),
                "description": str(item.get("description") or item.get("job") or "").strip(),
                "grants": [str(g) for g in grants] if isinstance(grants, list) else _string_list(grants),
            }
        )
    return out


def _approvals(value: Any) -> list[dict[str, Any]]:
    if is_none_text(value):
        return []
    items = value if isinstance(value, list) else [value]
    out: list[dict[str, Any]] = []
    for item in items:
        if isinstance(item, str):
            if is_none_text(item):
                continue
            out.append({"after": item.strip(), "required": True, "prompt": item.strip()})
            continue
        if not isinstance(item, dict):
            continue
        out.append(
            {
                "after": str(item.get("after") or item.get("node") or "").strip(),
                "required": bool(item.get("required", True)),
                "prompt": str(item.get("prompt") or item.get("text") or "Approve this step?").strip(),
            }
        )
    return out


def _limits(value: Any) -> dict[str, Any]:
    if is_none_text(value) or value is None:
        value = {}
    if isinstance(value, str):
        parsed: dict[str, Any] = {}
        for line in re.split(r"[\n;]+", value):
            if ":" in line:
                key, raw = line.split(":", 1)
                parsed[slug(key).replace("-", "_")] = raw.strip()
        value = parsed
    if not isinstance(value, dict):
        value = {}
    allow = value.get("tool_allowlist") or value.get("tools") or []
    if isinstance(allow, str):
        allow = [] if is_none_text(allow) else [p.strip() for p in re.split(r"[,\s]+", allow) if p.strip()]
    allow = [str(x) for x in allow if str(x).lower() not in NONE_TOKENS]
    return {
        "max_steps": int(value.get("max_steps") or value.get("maxSteps") or 50),
        "max_loops": int(value.get("max_loops") or value.get("maxLoops") or 5),
        "tool_allowlist": allow,
    }


def _ensure_task(nodes: dict[str, Any], node_id: str, agent: str | None = None) -> str:
    if node_id not in nodes:
        nodes[node_id] = {"kind": "task", "agent": agent or node_id}
    return node_id


def _coerce_node(item: Any, index: int, nodes: dict[str, Any]) -> str:
    if isinstance(item, str):
        node_id = slug(item)
        _ensure_task(nodes, node_id, node_id)
        return node_id
    if not isinstance(item, dict):
        raise SpecError(f"flow item {index} must be a string or object")
    kind = str(item.get("kind") or item.get("type") or "task").strip().lower()
    kind = {"fanout": "parallel", "fan-out": "parallel", "approval": "human_gate", "human": "human_gate", "gate": "human_gate", "subagent": "nested", "sub-agent": "nested"}.get(kind, kind)
    node_id = str(item.get("id") or item.get("name") or "").strip()
    node: dict[str, Any]
    if kind == "task":
        agent = str(item.get("agent") or node_id or f"task_{index}").strip()
        node_id = node_id or agent
        node = {"kind": "task", "agent": agent}
        if item.get("on_fail"):
            node["on_fail"] = str(item["on_fail"])
        nodes[node_id] = node
        return node_id
    if kind == "parallel":
        node_id = node_id or f"parallel_{index}"
        raw_branches = item.get("branches") or item.get("children") or item.get("agents") or []
        branches: list[str] = []
        for branch in raw_branches:
            if isinstance(branch, str):
                branches.append(_ensure_task(nodes, slug(branch), slug(branch)))
            elif isinstance(branch, dict):
                branches.append(_coerce_node(branch, index, nodes))
        node = {"kind": "parallel", "branches": branches, "join": str(item.get("join") or "all")}
        nodes[node_id] = node
        return node_id
    if kind == "loop":
        node_id = node_id or f"loop_{index}"
        body = item.get("body")
        if isinstance(body, list):
            body_ids = [_coerce_node(part, index, nodes) if not isinstance(part, str) else _ensure_task(nodes, slug(part), slug(part)) for part in body]
        elif isinstance(body, str):
            body_ids = [_ensure_task(nodes, slug(body), slug(body))]
        else:
            body_ids = []
        node = {"kind": "loop", "body": body_ids[0] if len(body_ids) == 1 else body_ids, "max_iters": int(item.get("max_iters") or 3)}
        if item.get("until"):
            node["until"] = item["until"]
        if item.get("require_until"):
            node["require_until"] = True
        nodes[node_id] = node
        return node_id
    if kind == "supervisor":
        node_id = node_id or str(item.get("agent") or f"supervisor_{index}")
        workers = [slug(str(w)) for w in (item.get("workers") or [])]
        for worker in workers:
            _ensure_task(nodes, worker, worker)
        node = {
            "kind": "supervisor",
            "agent": str(item.get("agent") or node_id),
            "workers": workers,
            "max_dispatch": int(item.get("max_dispatch") or 4),
        }
        nodes[node_id] = node
        return node_id
    if kind == "router":
        node_id = node_id or str(item.get("agent") or f"router_{index}")
        node = {"kind": "router", "routes": {str(k): str(v) for k, v in (item.get("routes") or {}).items()}}
        if item.get("agent"):
            node["agent"] = str(item["agent"])
        if item.get("state_key"):
            node["state_key"] = str(item["state_key"])
        nodes[node_id] = node
        return node_id
    if kind == "human_gate":
        node_id = node_id or f"approve_{index}"
        node = {"kind": "human_gate", "prompt": str(item.get("prompt") or "Approve this step?")}
        if item.get("on_reject"):
            node["on_reject"] = str(item["on_reject"])
        nodes[node_id] = node
        return node_id
    if kind == "nested":
        node_id = node_id or f"nested_{index}"
        node = {"kind": "nested", "spec": item.get("spec") or {}}
        if item.get("input_from"):
            node["input_from"] = str(item["input_from"])
        if item.get("output_as"):
            node["output_as"] = str(item["output_as"])
        nodes[node_id] = node
        return node_id
    if kind == "critic":
        agent = str(item.get("agent") or node_id or "critic")
        node_id = node_id or agent
        node = {"kind": "critic", "agent": agent, "max_iters": int(item.get("max_iters") or 2)}
        if item.get("retry"):
            node["retry"] = str(item["retry"])
        nodes[node_id] = node
        return node_id
    raise SpecError(f"unsupported flow kind {kind!r}")


def normalize_flow(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict) and isinstance(raw.get("nodes"), dict):
        raw_nodes = {str(k): dict(v) if isinstance(v, dict) else v for k, v in raw["nodes"].items()}
        start = str(raw.get("start") or next(iter(raw_nodes), ""))
        return {"start": start, "nodes": raw_nodes}
    if not isinstance(raw, list):
        raise SpecError("flow must be a list or a {start, nodes} object")
    nodes: dict[str, Any] = {}
    order: list[str] = []
    for index, item in enumerate(raw):
        node_id = _coerce_node(item, index, nodes)
        order.append(node_id)
    for left, right in zip(order, order[1:]):
        node = nodes[left]
        if node.get("kind") == "router":
            continue
        node.setdefault("next", right)
    if not order:
        raise SpecError("flow is empty")
    return {"start": order[0], "nodes": nodes}


def normalize(raw: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise SpecError("spec must be an object")
    data = dict(raw)
    name = str(data.get("name") or data.get("id") or "").strip()
    spec: dict[str, Any] = {
        "name": slug(name) if name else "",
        "goal": str(data.get("goal") or data.get("purpose") or "").strip(),
        "users": _string_list(data.get("users")),
        "inputs": _fields(data.get("inputs")),
        "outputs": _fields(data.get("outputs")),
        "agents": _agents(data.get("agents")),
        "tools": _tools(data.get("tools")),
        "approvals": _approvals(data.get("approvals")),
        "hard_limits": _limits(data.get("hard_limits") or data.get("limits")),
        "done_when": _string_list(data.get("done_when") or data.get("done")),
        "present": list(data.get("present") or []),
    }
    if "flow" in data and data["flow"] not in (None, ""):
        spec["flow"] = normalize_flow(data["flow"])
    else:
        spec["flow"] = {"start": "", "nodes": {}}
    # Push tool grants onto matching agents when only tools.grants is set.
    grants_by_agent: dict[str, set[str]] = {}
    for tool in spec["tools"]:
        for agent_name in tool.get("grants") or []:
            grants_by_agent.setdefault(agent_name, set()).add(tool["name"])
    for agent in spec["agents"]:
        extra = grants_by_agent.get(agent["name"], set())
        agent["tools"] = sorted(set(agent.get("tools") or []) | extra)
    # If approvals exist but flow has no human_gate after that node, leave it;
    # validate.py will require matching gates when required approvals are set.
    return spec


def dumps_json(spec: dict[str, Any]) -> str:
    payload = {k: spec[k] for k in SPEC_FIELDS if k in spec}
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def spec_for_compare(spec: dict[str, Any]) -> str:
    payload = {k: spec[k] for k in SPEC_FIELDS if k in spec}
    return json.dumps(payload, sort_keys=True)
