import json
import re
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT_DIR / "docs" / "kanban.schema.json"
SAMPLE_PATH = ROOT_DIR / "docs" / "kanban.sample.json"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _matches_type(value: object, expected_type: str) -> bool:
    if expected_type == "object":
        return isinstance(value, dict)
    if expected_type == "array":
        return isinstance(value, list)
    if expected_type == "string":
        return isinstance(value, str)
    if expected_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    return True


def _validate(
    value: object,
    schema: dict,
    root_schema: dict,
    path: str = "$",
) -> list[str]:
    if "$ref" in schema:
        ref = schema["$ref"]
        if not ref.startswith("#/$defs/"):
            return [f"{path}: unsupported ref {ref}"]
        def_key = ref.split("/")[-1]
        target = root_schema["$defs"][def_key]
        return _validate(value, target, root_schema, path)

    errors: list[str] = []

    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: expected const {schema['const']!r}")
        return errors

    expected_type = schema.get("type")
    if isinstance(expected_type, str) and not _matches_type(value, expected_type):
        errors.append(f"{path}: expected type {expected_type}")
        return errors

    if isinstance(value, dict):
        required = schema.get("required", [])
        for key in required:
            if key not in value:
                errors.append(f"{path}: missing required key {key!r}")

        properties = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in properties:
                    errors.append(f"{path}: unexpected key {key!r}")

        for key, prop_schema in properties.items():
            if key in value:
                errors.extend(
                    _validate(value[key], prop_schema, root_schema, f"{path}.{key}")
                )

    if isinstance(value, list):
        min_items = schema.get("minItems")
        max_items = schema.get("maxItems")
        if min_items is not None and len(value) < min_items:
            errors.append(f"{path}: expected at least {min_items} items")
        if max_items is not None and len(value) > max_items:
            errors.append(f"{path}: expected at most {max_items} items")

        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for index, item in enumerate(value):
                errors.extend(
                    _validate(item, item_schema, root_schema, f"{path}[{index}]")
                )

    if isinstance(value, str):
        min_length = schema.get("minLength")
        max_length = schema.get("maxLength")
        if min_length is not None and len(value) < min_length:
            errors.append(f"{path}: expected minLength {min_length}")
        if max_length is not None and len(value) > max_length:
            errors.append(f"{path}: expected maxLength {max_length}")

        pattern = schema.get("pattern")
        if pattern and re.match(pattern, value) is None:
            errors.append(f"{path}: pattern mismatch")

    if isinstance(value, int) and not isinstance(value, bool):
        minimum = schema.get("minimum")
        if minimum is not None and value < minimum:
            errors.append(f"{path}: expected minimum {minimum}")

    return errors


def test_kanban_schema_accepts_sample_instance() -> None:
    schema = load_json(SCHEMA_PATH)
    sample = load_json(SAMPLE_PATH)
    errors = _validate(sample, schema, schema)
    assert errors == []
