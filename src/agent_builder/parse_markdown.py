"""Load the beginner markdown outline into the same spec as YAML."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .errors import SpecError
from .spec import is_none_text, normalize, slug

HEADING_ALIASES = {
    "name": "name",
    "title": "name",
    "goal": "goal",
    "purpose": "goal",
    "users": "users",
    "user": "users",
    "inputs": "inputs",
    "input": "inputs",
    "outputs": "outputs",
    "output": "outputs",
    "agents": "agents",
    "agent": "agents",
    "tools": "tools",
    "tool": "tools",
    "flow": "flow",
    "approvals": "approvals",
    "approval": "approvals",
    "hard limits": "hard_limits",
    "hard_limits": "hard_limits",
    "limits": "hard_limits",
    "done when": "done_when",
    "done_when": "done_when",
    "done": "done_when",
}

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
BULLET_RE = re.compile(r"^[-*]\s+(.*)$")
NUMBER_RE = re.compile(r"^\d+[.)]\s+(.*)$")


def load_markdown(source: str | Path) -> dict[str, Any]:
    if isinstance(source, Path) or (isinstance(source, str) and "\n" not in source and Path(source).exists()):
        text = Path(source).read_text(encoding="utf-8")
    else:
        text = str(source)
    return loads_markdown(text)


def loads_markdown(text: str) -> dict[str, Any]:
    sections = _split_sections(text)
    if not sections:
        raise SpecError("markdown spec has no headings (Goal, Users, Inputs, ...)")
    raw: dict[str, Any] = {}
    present: list[str] = []
    for key, body in sections.items():
        present.append(key)
        raw[key] = _parse_section(key, body)
    spec = normalize(raw)
    spec["present"] = sorted(set(present))
    return spec


def _split_sections(text: str) -> dict[str, str]:
    sections: dict[str, str] = {}
    current: str | None = None
    buf: list[str] = []
    fence = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            fence = not fence
            if current:
                buf.append(line)
            continue
        match = HEADING_RE.match(line) if not fence else None
        if match:
            heading = match.group(2).strip().lower()
            heading = re.sub(r"[^a-z0-9 _-]+", "", heading).strip()
            mapped = HEADING_ALIASES.get(heading)
            if mapped:
                if current:
                    sections[current] = "\n".join(buf).strip()
                current = mapped
                buf = []
                continue
        if current is not None:
            buf.append(line)
    if current:
        sections[current] = "\n".join(buf).strip()
    return sections


def _parse_section(key: str, body: str) -> Any:
    if key in {"name", "goal"}:
        return body.strip()
    if key in {"users", "done_when"}:
        return _bullets_or_lines(body)
    if key == "inputs":
        return [_parse_named_item(item, default_type="string") for item in _bullets_or_lines(body)]
    if key == "outputs":
        return [_parse_named_item(item, default_type="string") for item in _bullets_or_lines(body)]
    if key == "agents":
        return [_parse_agent(item) for item in _bullets_or_lines(body)]
    if key == "tools":
        items = [item for item in _bullets_or_lines(body) if not is_none_text(item)]
        if is_none_text(body) or not items:
            return []
        return [_parse_tool(item) for item in items]
    if key == "approvals":
        items = [item for item in _bullets_or_lines(body) if not is_none_text(item)]
        if is_none_text(body) or not items:
            return []
        return [_parse_approval(item) for item in items]
    if key == "hard_limits":
        return _parse_limits(body)
    if key == "flow":
        return _parse_flow(body)
    return body


def _bullets_or_lines(body: str) -> list[str]:
    if is_none_text(body):
        return []
    items: list[str] = []
    for line in body.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        bullet = BULLET_RE.match(stripped)
        numbered = NUMBER_RE.match(stripped)
        if bullet:
            items.append(bullet.group(1).strip())
        elif numbered:
            items.append(numbered.group(1).strip())
        else:
            items.append(stripped)
    return items


def _parse_named_item(text: str, default_type: str) -> dict[str, Any]:
    if is_none_text(text):
        return {"name": "item", "type": default_type, "required": True, "description": ""}
    required = True
    if re.search(r"\boptional\b", text, re.I):
        required = False
    if re.search(r"\brequired\b", text, re.I):
        required = True
    type_name = default_type
    type_match = re.search(r"\(([^)]+)\)", text)
    remainder = text
    if type_match:
        inner = type_match.group(1)
        type_name = re.split(r"[,\s]+", inner)[0]
        remainder = (text[: type_match.start()] + text[type_match.end() :]).strip()
    name, _, desc = remainder.partition(":")
    name = name.strip().strip("-")
    return {
        "name": slug(name) if name else "field",
        "type": type_name.strip() or default_type,
        "required": required,
        "description": desc.strip(),
    }


def _parse_agent(text: str) -> dict[str, Any]:
    name, _, job = text.partition(":")
    return {"name": slug(name), "job": job.strip() or name.strip(), "tools": []}


def _parse_tool(text: str) -> dict[str, Any]:
    if is_none_text(text):
        return {"name": "none", "grants": [], "description": ""}
    grants: list[str] = []
    grant_match = re.search(r"granted to ([^.;]+)", text, re.I)
    if grant_match:
        grants = [slug(part) for part in re.split(r",| and ", grant_match.group(1)) if part.strip()]
        text = (text[: grant_match.start()] + text[grant_match.end() :]).strip(" -:;")
    paren = re.search(r"\(([^)]+)\)", text)
    if paren and not grants:
        maybe = [slug(part) for part in re.split(r",| and ", paren.group(1)) if part.strip()]
        if maybe:
            grants = maybe
            text = (text[: paren.start()] + text[paren.end() :]).strip()
    name, _, desc = text.partition(":")
    return {"name": slug(name), "description": desc.strip(), "grants": grants}


def _parse_approval(text: str) -> dict[str, Any]:
    after = ""
    after_match = re.search(r"after\s+([a-z0-9_-]+)", text, re.I)
    if after_match:
        after = slug(after_match.group(1))
    required = not re.search(r"\boptional\b", text, re.I)
    prompt = text
    if ":" in text:
        prompt = text.split(":", 1)[1].strip()
    return {"after": after or "critic", "required": required, "prompt": prompt or "Approve this step?"}


def _parse_limits(body: str) -> dict[str, Any]:
    limits: dict[str, Any] = {}
    for line in _bullets_or_lines(body):
        key, _, raw = line.partition(":")
        key = slug(key).replace("-", "_")
        value = raw.strip()
        if key in {"tool_allowlist", "tools"}:
            limits["tool_allowlist"] = [] if is_none_text(value) else [slug(p) for p in re.split(r"[,\s]+", value) if p.strip()]
        elif key in {"max_steps", "max_loops"}:
            digits = re.search(r"\d+", value)
            limits[key] = int(digits.group(0)) if digits else value
        else:
            limits[key] = value
    return limits


def _parse_flow(body: str) -> list[Any] | dict[str, Any]:
    fence = re.search(r"```(?:yaml|yml)?\n(.*?)```", body, re.S | re.I)
    if fence:
        import yaml

        loaded = yaml.safe_load(fence.group(1))
        if isinstance(loaded, dict) and "nodes" in loaded:
            return loaded
        if isinstance(loaded, list):
            return loaded
    steps = _bullets_or_lines(body)
    if not steps:
        raise SpecError("Flow section is empty")
    flow: list[Any] = []
    parallel_ids: list[str] = []
    for index, step in enumerate(steps):
        node = _parse_flow_step(step, index, parallel_ids)
        flow.append(node)
        if isinstance(node, dict) and node.get("kind") == "parallel":
            parallel_ids.append(str(node.get("id") or f"parallel_{index}"))
    return flow


def _parse_flow_step(step: str, index: int, parallel_ids: list[str]) -> Any:
    lower = step.lower()
    if re.search(r"\bcritic\b", lower):
        max_iters = 2
        found = re.search(r"max\s*(\d+)", lower)
        if found:
            max_iters = int(found.group(1))
        retry = None
        retry_match = re.search(r"retry(?:\s+the)?\s+(.+)$", step, re.I)
        if retry_match:
            target = retry_match.group(1).strip().strip(".")
            if "parallel" in target.lower() or "specialist" in target.lower():
                retry = parallel_ids[-1] if parallel_ids else "specialists"
            else:
                names = _extract_agent_names(target)
                retry = slug(names[0] if names else target)
        return {"id": "critic", "kind": "critic", "agent": "critic", "max_iters": max_iters, "retry": retry}
    if re.search(r"\bhuman\b|\bapproval\b|\bgate\b", lower):
        return {"id": "approve", "kind": "human_gate", "prompt": step}
    if re.search(r"\bsupervisor\b", lower):
        workers = _extract_agent_names(step)
        workers = [w for w in workers if w != "supervisor"]
        return {"id": "supervisor", "kind": "supervisor", "agent": "supervisor", "workers": workers, "max_dispatch": 4}
    if re.search(r"\brouter\b|\bif\b.+\bthen\b", lower):
        return {"id": "router", "kind": "router", "state_key": "memory.route", "routes": {"default": "finalizer"}}
    if re.search(r"\bnested\b|\bsub-?agent\b", lower):
        return {"id": "nested", "kind": "nested", "spec": {}}
    if re.search(r"\bparallel\b|\bfan-?out\b", lower):
        names = _extract_agent_names(step)
        node_id = "specialists" if re.search(r"specialist", lower) else f"parallel_{index + 1}"
        return {
            "id": node_id,
            "kind": "parallel",
            "join": "any" if "join any" in lower else "all",
            "branches": names,
        }
    if re.search(r"\bloop\b", lower):
        body = _extract_agent_names(step)
        return {"id": f"loop_{index + 1}", "kind": "loop", "body": body or ["worker"], "max_iters": 3}
    names = _extract_agent_names(step)
    return names[0] if names else slug(step)


def _extract_agent_names(text: str) -> list[str]:
    cleaned = re.sub(r"\([^)]*\)", "", text)
    cleaned = re.sub(
        r"\b(parallel|join|fan-?out|all|any|loop|critic|human|approval|gate|then|and|the|retry|max|supervisor|workers?|nested|sub-?agent|router)\b",
        " ",
        cleaned,
        flags=re.I,
    )
    parts = re.split(r"[,/]| and ", cleaned)
    names: list[str] = []
    for part in parts:
        token = part.strip(" .:;-")
        if not token or " " in token:
            # take last word if it looks like a slug
            bits = [slug(b) for b in token.split() if slug(b)]
            names.extend(b for b in bits if b not in {"a", "an", "to", "on", "of"})
        else:
            names.append(slug(token))
    # de-dupe preserving order
    seen: set[str] = set()
    out: list[str] = []
    for name in names:
        if name and name not in seen:
            seen.add(name)
            out.append(name)
    return out
