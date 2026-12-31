"""Validate flat JSON decisions from a model before any host-controlled write."""
import json

from evidence_gate import label, mapping, require, unique

TYPES = {"string": str, "integer": int, "boolean": bool}


def decode(text, fields, *, limit=8192):
    """Require exact keys and scalar types. A schema is supplied by the trusted host."""
    require(type(limit) is int and limit > 0 and isinstance(text, str)
            and 0 < len(text.encode("utf8")) <= limit, "invalid output size")
    require(mapping(fields) and fields, "empty or invalid field contract")
    try:
        data = json.loads(text, object_pairs_hook=unique)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("expected a single JSON object") from exc
    require(mapping(data) and data.keys() == fields.keys(), "output fields differ from contract")
    for key, spec in fields.items():
        require(mapping(spec) and set(spec) <= {"type", "enum"} and label(spec.get("type"))
                and spec["type"] in TYPES, f"{key}: invalid contract")
        kind = TYPES[spec["type"]]
        value = data[key]
        require(type(value) is kind, f"{key}: expected {spec['type']}")
        if kind is str:
            require(value.strip() and "\x00" not in value, f"{key}: empty or invalid text")
            value.encode("utf8")
        if "enum" in spec:
            choices = spec["enum"]
            require(isinstance(choices, list) and choices and all(type(v) is kind for v in choices),
                    f"{key}: invalid choices")
            require(value in choices, f"{key}: unknown choice")
    return data


def preserve(original, changes):
    """Combine host-owned fields with separate, already validated derived fields."""
    require(mapping(original) and mapping(changes) and original.keys().isdisjoint(changes),
            "invalid fields or attempted overwrite")
    return {**original, **changes}
