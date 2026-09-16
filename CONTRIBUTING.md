# Contributing

agent-builder is a **mother agent / plugin**, not a CLI product and not a skill.

## Setup

Python 3.11+.

```text
python -m pip install -e ".[dev]"
python -m pytest
```

## Where to change things

- Interview / refuse text: `src/agent_builder/interview.py` and `docs/interview.md`
- Markdown / YAML compile: `parse_markdown.py`, `parse_yaml.py`, `spec.py`
- Graph rules: `validate.py`
- Runner: `src/agent_builder/kernel/`
- Emitted tree: `generate.py`, `templates.py`
- Host surfaces: `AGENTS.md`, `agents/agent-builder.md`, `.github/agents/agent-builder.agent.md`

New flow kinds need a kernel implementation, a validator rule, a YAML example, and a test that runs the graph with scripted adapters (no live model).

## Do not

- Add a user-facing `agent-builder` command
- Add LangGraph / LangChain / CrewAI
- Skip traces or human gates
- Invent spec fields during generation
