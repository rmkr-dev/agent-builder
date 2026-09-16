# Generate

The mother agent emits a **standalone** directory. The kernel is copied, not referenced.

## Prefer the library

When Python 3.11+ is available (normal for host machines):

```python
from pathlib import Path
from agent_builder.generate import emit, load_and_emit

load_and_emit(Path("spec.yaml"), Path("generated/my-agent"))
# or
# emit(spec_dict, Path("generated/my-agent"), original_markdown=text)
```

This is a library call used by hosts and tests. There is no user-facing `agent-builder` command.

## Destination layout

```text
my-agent/
  spec.yaml
  spec.json
  spec.md                 # if the source was markdown
  kernel/                 # copied runner
  AGENTS.md               # Codex
  agents/my-agent.md      # Claude Code
  .claude-plugin/
    plugin.json
    marketplace.json
  .github/
    agents/my-agent.agent.md
    copilot-instructions.md
  tests/test_graph.py
  docs/SPEC.md
  docs/RELIABILITY.md
  README.md
  pyproject.toml
```

Refuse to write into a non-empty directory.

## After emit

From the generated directory:

```text
python -m pip install -e ".[dev]"
python -m pytest
```

`python -m pytest` is tests/CI, not a product CLI.
