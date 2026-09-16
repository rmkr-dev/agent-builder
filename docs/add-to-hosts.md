# Add agent-builder to hosts

## Claude Code

Install from GitHub:

```text
/plugin marketplace add rmkr-dev/agent-builder
/plugin install agent-builder@agent-builder
```

From a local clone:

```text
/plugin marketplace add /absolute/path/to/agent-builder
/plugin install agent-builder@agent-builder
```

Or:

```text
claude --plugin-dir /absolute/path/to/agent-builder
```

Then ask to build an agent, or invoke the `agent-builder` agent. Layout follows the current Claude Code plugin rules: only `plugin.json` (and this repo's `marketplace.json`) live under `.claude-plugin/`; the agent definition is `agents/agent-builder.md`.

## Codex

Codex reads `AGENTS.md`. Open this repository as the working project, or copy `AGENTS.md` into another project if you want the mother playbook there.

Ask Codex to interview you and generate a standalone agent directory.

## GitHub Copilot

Use `.github/agents/agent-builder.agent.md` as a custom agent (repository copy or copied into another repo). Select **agent-builder** in the agent picker. `.github/copilot-instructions.md` reminds Copilot to follow the playbook when this repo is the workspace.

## Generated agents

Each generated directory repeats these three surfaces so the **child** agent is also addable to Claude Code, Codex, and Copilot without this mother repo.
