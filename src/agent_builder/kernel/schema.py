"""Small schema checker used for inputs, outputs, and tool payloads."""

from __future__ import annotations

from typing import Any

from .errors import SchemaError


def _type_name(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int) and not isinstance(value, bool):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _matches(declared: str, actual: str) -> bool:
    declared = (declared or "any").lower()
    if declared in {"any", "*", "object"} and actual == "object":
        if declared in {"any", "*"}:
            return True
    if declared in {"any", "*"}:
        return True
    if declared in {"str", "string", "markdown", "text"}:
        return actual == "string"
    if declared in {"int", "integer"}:
        return actual == "integer"
    if declared in {"float", "number"}:
        return actual in {"integer", "number"}
    if declared in {"bool", "boolean"}:
        return actual == "boolean"
    if declared in {"list", "array"}:
        return actual == "array"
    if declared in {"dict", "object", "json"}:
        return actual == "object"
    return declared == actual


def check_value(value: Any, declared_type: str, path: str) -> None:
    actual = _type_name(value)
    if not _matches(declared_type, actual):
        raise SchemaError(f"{path}: expected {declared_type}, got {actual}")


def _fields(spec_fields: list[Any] | None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in spec_fields or []:
        if isinstance(item, str):
            out.append({"name": item, "type": "any", "required": True})
        elif isinstance(item, dict) and item.get("name"):
            row = dict(item)
            row.setdefault("type", "any")
            row.setdefault("required", True)
            out.append(row)
    return out


def check_inputs(spec: dict[str, Any], inputs: dict[str, Any]) -> None:
    if not isinstance(inputs, dict):
        raise SchemaError("inputs must be an object")
    known = {f["name"] for f in _fields(spec.get("inputs"))}
    for field in _fields(spec.get("inputs")):
        name = field["name"]
        if field.get("required", True) and name not in inputs:
            raise SchemaError(f"inputs.{name}: required")
        if name in inputs:
            check_value(inputs[name], str(field.get("type") or "any"), f"inputs.{name}")
    extra = set(inputs) - known if known else set()
    # Extra keys are allowed so hosts can pass context, but required keys must match.


def check_outputs(spec: dict[str, Any], output: Any) -> None:
    fields = _fields(spec.get("outputs"))
    if not fields:
        return
    if len(fields) == 1 and not isinstance(output, dict):
        check_value(output, str(fields[0].get("type") or "any"), f"outputs.{fields[0]['name']}")
        return
    if not isinstance(output, dict):
        raise SchemaError("outputs must be an object")
    for field in fields:
        name = field["name"]
        if field.get("required", True) and name not in output:
            raise SchemaError(f"outputs.{name}: required")
        if name in output:
            check_value(output[name], str(field.get("type") or "any"), f"outputs.{name}")
