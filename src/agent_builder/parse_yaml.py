"""Load the pro YAML authoring format."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .errors import SpecError
from .spec import normalize


def load_yaml(source: str | Path) -> dict[str, Any]:
    if isinstance(source, Path):
        text = source.read_text(encoding="utf-8")
    elif isinstance(source, str) and "\n" not in source and Path(source).exists():
        text = Path(source).read_text(encoding="utf-8")
    else:
        text = str(source)
    return loads_yaml(text)


def loads_yaml(text: str) -> dict[str, Any]:
    try:
        raw = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise SpecError(f"invalid YAML: {exc}") from exc
    if not isinstance(raw, dict):
        raise SpecError("YAML spec must be a mapping")
    present = [key for key in raw.keys() if raw[key] is not None]
    spec = normalize(raw)
    spec["present"] = sorted(set(present) | set(spec.get("present") or []))
    return spec
