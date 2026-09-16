from agent_builder.parse_yaml import load_yaml
from tests.conftest import EXAMPLES


def test_series_yaml_sequence():
    spec = load_yaml(EXAMPLES / "series-summarizer" / "spec.yaml")
    assert spec["name"] == "series-summarizer"
    assert list(spec["flow"]["nodes"])[0] == "intake" or spec["flow"]["start"] == "intake"
    assert spec["flow"]["nodes"]["intake"]["kind"] == "task"
    assert spec["tools"] == []
    assert "tools" in spec["present"]


def test_research_yaml_graph():
    spec = load_yaml(EXAMPLES / "research-brief" / "spec.yaml")
    nodes = spec["flow"]["nodes"]
    assert nodes["specialists"]["kind"] == "parallel"
    assert nodes["critic"]["retry"] == "specialists"
    assert nodes["approve"]["kind"] == "human_gate"
    assert spec["hard_limits"]["tool_allowlist"] == ["web_search"]
    assert spec["flow"]["nodes"]["planner"]["next"] == "specialists"
    assert spec["flow"]["nodes"]["specialists"]["next"] == "joiner"
    assert spec["flow"]["nodes"]["joiner"]["next"] == "critic"
    assert spec["flow"]["nodes"]["critic"]["next"] == "approve"
    assert spec["flow"]["nodes"]["approve"]["next"] == "finalizer"
