from agent_builder.parse_markdown import load_markdown
from agent_builder.parse_yaml import load_yaml
from tests.conftest import EXAMPLES


def _shape(spec: dict) -> dict:
    nodes = spec["flow"]["nodes"]
    return {
        "name": spec["name"],
        "start": spec["flow"]["start"],
        "kinds": {nid: node["kind"] for nid, node in nodes.items()},
        "nexts": {nid: node.get("next") for nid, node in nodes.items()},
        "agents": [a["name"] for a in spec["agents"]],
        "tool_grants": {t["name"]: sorted(t["grants"]) for t in spec["tools"]},
        "allowlist": spec["hard_limits"]["tool_allowlist"],
        "approval_required": [bool(a.get("required", True)) for a in spec["approvals"]],
    }


def test_series_markdown_and_yaml_compile_to_same_graph():
    md = load_markdown(EXAMPLES / "series-summarizer" / "spec.md")
    yml = load_yaml(EXAMPLES / "series-summarizer" / "spec.yaml")
    assert _shape(md) == _shape(yml)


def test_research_markdown_and_yaml_compile_to_same_graph():
    md = load_markdown(EXAMPLES / "research-brief" / "spec.md")
    yml = load_yaml(EXAMPLES / "research-brief" / "spec.yaml")
    assert _shape(md) == _shape(yml)
