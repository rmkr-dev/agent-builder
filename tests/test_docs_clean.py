from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCAN = [
    ROOT / "README.md",
    ROOT / "CHANGELOG.md",
    ROOT / "CONTRIBUTING.md",
    ROOT / "SECURITY.md",
    ROOT / "AGENTS.md",
    ROOT / "docs",
    ROOT / "agents",
    ROOT / "examples",
    ROOT / ".github",
    ROOT / ".claude-plugin",
]


def test_product_docs_do_not_mention_cursor():
    hits: list[str] = []
    for start in SCAN:
        paths = [start] if start.is_file() else list(start.rglob("*"))
        for path in paths:
            if not path.is_file():
                continue
            if path.suffix.lower() not in {".md", ".json", ".yml", ".yaml", ".txt", ".toml"}:
                continue
            text = path.read_text(encoding="utf-8")
            if "cursor" in text.lower():
                hits.append(str(path.relative_to(ROOT)))
    assert hits == []
