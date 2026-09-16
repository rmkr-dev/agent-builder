from agent_builder.interview import find_gaps
from agent_builder.parse_markdown import load_markdown
from agent_builder.parse_yaml import load_yaml
from agent_builder.validate import validate
from tests.conftest import EXAMPLES


def test_in_repo_examples_are_complete_and_valid():
    files = list(EXAMPLES.glob("*/spec.yaml")) + list(EXAMPLES.glob("*/spec.md"))
    assert len(files) >= 4
    for path in files:
        spec = load_markdown(path) if path.suffix == ".md" else load_yaml(path)
        assert find_gaps(spec) == [], path
        validate(spec)


def test_example_names():
    names = {p.parent.name for p in EXAMPLES.glob("*/spec.yaml")}
    assert names == {"series-summarizer", "research-brief"}
