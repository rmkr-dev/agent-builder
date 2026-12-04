# Changelog

## [Unreleased]

- Remove unused `json` import in `src/agent_builder/generate.py` and unused `extra` local in `src/agent_builder/kernel/schema.py` so `ruff check .` passes cleanly.
- Fix type annotations and variable reuse in `src/agent_builder/spec.py`, `src/agent_builder/validate.py`, and `src/agent_builder/parse_markdown.py` so `mypy` passes with zero errors.
- Add regression tests for extra input context keys in `tests/test_kernel.py` and fenced YAML `{start, nodes}` flows in `tests/test_parse_markdown.py`.

## 1.0.0

- Mother agent plugin for Claude Code, Codex, and GitHub Copilot.
- Dual spec: beginner markdown outline and pro YAML, compiled to one graph.
- Standalone emit with copied Python kernel, host files, tests, and docs.
- Kernel coverage for series, parallel join, critic loop, approval, router, supervisor, nested sub-agent, and bounded loop.
- In-repo examples: `series-summarizer` and `research-brief`.
