"""Emit a standalone agent directory with a copied kernel and host files."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from .errors import IncompleteSpecError, SpecError
from .interview import find_gaps, refuse_message
from .spec import dumps_json, normalize
from .validate import validate
from . import templates


def kernel_src() -> Path:
    return Path(__file__).resolve().parent / "kernel"


def emit(spec: dict[str, Any], dest: str | Path, *, original_markdown: str | None = None) -> Path:
    spec = normalize(spec)
    gaps = find_gaps(spec)
    if gaps:
        raise IncompleteSpecError(gaps, refuse_message(gaps))
    validate(spec)
    dest = Path(dest)
    if dest.exists() and any(dest.iterdir()):
        raise SpecError(f"destination {dest} is not empty")
    dest.mkdir(parents=True, exist_ok=True)

    (dest / "spec.json").write_text(dumps_json(spec), encoding="utf-8")
    (dest / "spec.yaml").write_text(templates.spec_yaml(spec), encoding="utf-8")
    if original_markdown:
        (dest / "spec.md").write_text(original_markdown, encoding="utf-8")

    kernel_dest = dest / "kernel"
    shutil.copytree(
        kernel_src(),
        kernel_dest,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        dirs_exist_ok=True,
    )

    (dest / "README.md").write_text(templates.generated_readme(spec), encoding="utf-8")
    (dest / "AGENTS.md").write_text(templates.playbook(spec, host="OpenAI Codex via AGENTS.md"), encoding="utf-8")
    (dest / "pyproject.toml").write_text(templates.pyproject(spec), encoding="utf-8")
    (dest / ".gitignore").write_text(templates.gitignore(), encoding="utf-8")

    claude_plugin = dest / ".claude-plugin"
    claude_plugin.mkdir(parents=True, exist_ok=True)
    (claude_plugin / "plugin.json").write_text(templates.plugin_json(spec), encoding="utf-8")
    (claude_plugin / "marketplace.json").write_text(templates.marketplace_json(spec), encoding="utf-8")
    agents_dir = dest / "agents"
    agents_dir.mkdir(exist_ok=True)
    (agents_dir / f"{spec['name']}.md").write_text(templates.claude_agent(spec), encoding="utf-8")

    github_agents = dest / ".github" / "agents"
    github_agents.mkdir(parents=True, exist_ok=True)
    (github_agents / f"{spec['name']}.agent.md").write_text(templates.copilot_agent(spec), encoding="utf-8")
    (dest / ".github" / "copilot-instructions.md").write_text(templates.copilot_instructions(spec), encoding="utf-8")

    docs = dest / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "SPEC.md").write_text(templates.spec_doc(spec), encoding="utf-8")
    (docs / "RELIABILITY.md").write_text(templates.reliability_doc(spec), encoding="utf-8")

    tests = dest / "tests"
    tests.mkdir(exist_ok=True)
    (tests / "test_graph.py").write_text(templates.test_graph_py(spec), encoding="utf-8")
    (tests / "__init__.py").write_text("", encoding="utf-8")
    return dest


def load_and_emit(path: str | Path, dest: str | Path) -> Path:
    from .parse_markdown import load_markdown
    from .parse_yaml import load_yaml

    source = Path(path)
    original_md = None
    if source.suffix.lower() in {".md", ".markdown"}:
        spec = load_markdown(source)
        original_md = source.read_text(encoding="utf-8")
    else:
        spec = load_yaml(source)
    return emit(spec, dest, original_markdown=original_md)
