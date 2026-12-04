from agent_builder.parse_markdown import load_markdown
from tests.conftest import EXAMPLES
from tests.helpers import present_all


def test_series_markdown_is_sequential():
    spec = load_markdown(EXAMPLES / "series-summarizer" / "spec.md")
    assert spec["name"] == "series-summarizer"
    assert spec["flow"]["start"] == "intake"
    nodes = spec["flow"]["nodes"]
    assert nodes["intake"]["next"] == "writer"
    assert nodes["writer"]["next"] == "formatter"
    assert "next" not in nodes["formatter"]
    assert spec["tools"] == []
    assert spec["approvals"] == []
    assert "tools" in spec["present"]
    assert "approvals" in spec["present"]


def test_research_markdown_has_parallel_critic_and_gate():
    spec = load_markdown(EXAMPLES / "research-brief" / "spec.md")
    nodes = spec["flow"]["nodes"]
    assert spec["flow"]["start"] == "planner"
    assert nodes["specialists"]["kind"] == "parallel"
    assert set(nodes["specialists"]["branches"]) == {"specialist-a", "specialist-b"}
    assert nodes["critic"]["kind"] == "critic"
    assert nodes["critic"]["retry"] == "specialists"
    assert nodes["critic"]["max_iters"] == 2
    assert nodes["approve"]["kind"] == "human_gate"
    grants = {t["name"]: t["grants"] for t in spec["tools"]}
    assert set(grants["web_search"]) == {"specialist-a", "specialist-b"}
    assert "web_search" in {a["name"]: a for a in spec["agents"]}["specialist-a"]["tools"]


def test_markdown_none_tools_is_explicit_empty():
    text = (EXAMPLES / "series-summarizer" / "spec.md").read_text(encoding="utf-8")
    spec = present_all(load_markdown(text))
    assert spec["tools"] == []


def test_markdown_fenced_yaml_graph_flow():
    md = """# Name
demo-agent

## Goal
Summarize a topic cleanly.

## Users
- engineers

## Inputs
- topic (string)

## Outputs
- summary (string)

## Agents
- writer: writes summary

## Tools
- none

## Flow
```yaml
start: writer
nodes:
  writer:
    kind: task
    agent: writer
```

## Approvals
- none

## Hard limits
- max_steps: 5

## Done when
- summary is emitted
"""
    spec = load_markdown(md)
    assert spec["flow"]["start"] == "writer"
    assert spec["flow"]["nodes"]["writer"]["kind"] == "task"
