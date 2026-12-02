"""Bounded local control contracts for the Rust retrieval authority."""

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

_CONTRACTS = Path(__file__).resolve().parents[2] / "contracts"
_DEFS = json.loads((_CONTRACTS / "rag.schema.json").read_bytes())["$defs"]
FRAME_BYTES = 131_072


def _check(value, spec):
    if "$ref" in spec:
        return _check(value, _DEFS[spec["$ref"].rsplit("/", 1)[1]])
    if "anyOf" in spec:
        for branch in spec["anyOf"]:
            try:
                _check(value, branch)
                return
            except ValueError:
                pass
        raise ValueError("Invalid nullable retrieval field")
    if "const" in spec:
        if type(value) is not type(spec["const"]) or value != spec["const"]:
            raise ValueError("Unsupported retrieval contract value")
        return
    if "enum" in spec:
        if value not in spec["enum"]:
            raise ValueError("Unknown retrieval state")
        return
    kind = spec["type"]
    actual = {"object": dict, "array": list, "integer": int, "string": str,
              "boolean": bool, "null": type(None)}[kind]
    if type(value) is not actual:
        raise ValueError("Invalid retrieval field type")
    if kind == "object":
        if set(value) != set(spec["required"]):
            raise ValueError("Missing or unexpected retrieval fields")
        for field, child in spec["properties"].items():
            _check(value[field], child)
    elif kind == "array":
        if not spec.get("minItems", 0) <= len(value) <= spec["maxItems"]:
            raise ValueError("Retrieval list exceeds limits")
        for item in value:
            _check(item, spec["items"])
        if spec.get("uniqueItems") and len(set(value)) != len(value):
            raise ValueError("Duplicate retrieval handles")
    elif kind == "string":
        size = len(value.encode("utf-8"))
        if not spec.get("minLength", 0) <= size <= spec.get("maxLength", FRAME_BYTES):
            raise ValueError("Retrieval field exceeds limits")
        if spec.get("minLength") and not value.strip():
            raise ValueError("Empty retrieval handle")
        if "pattern" in spec and not re.fullmatch(spec["pattern"], value):
            raise ValueError("Invalid retrieval digest")
    elif kind == "integer" and not spec["minimum"] <= value <= spec["maximum"]:
        raise ValueError("Invalid retrieval integer")


def validate(value, name):
    """Check the bounded strict wire type before relying on any grant."""
    if len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()) + 1 > FRAME_BYTES:
        raise ValueError("Retrieval control frame exceeds 128 KiB")
    _check(value, _DEFS[name])


@dataclass(frozen=True)
class TurnKey:
    session_id: str
    owner_scope: str
    revision: int
    epoch: int | None

    def wire(self):
        return asdict(self)


@dataclass(frozen=True)
class EvidenceItem:
    evidence_id: str
    source_id: str
    source_digest: str
    scope: str
    page: int | None
    section: str
    role: str
    span_ids: list[str]


@dataclass(frozen=True)
class EvidencePacket:
    version: int
    packet_id: str
    turn_key: TurnKey
    generation: str
    query_scope_fingerprint: str
    eligible_scopes: list[str]
    items: list[EvidenceItem]
    required_roles: list[str]
    missing_roles: list[str]
    source_verified: bool

    def wire(self):
        return asdict(self)


def validate_packet(packet, turn_key):
    validate(packet, "EvidencePacket")
    validate(turn_key, "TurnKey")
    if packet["turn_key"] != turn_key:
        raise ValueError("Evidence packet belongs to another turn")
    if not set(packet["missing_roles"]) <= set(packet["required_roles"]):
        raise ValueError("Unknown missing role")
    items = [EvidenceItem(**item) for item in packet["items"]]
    if len({i.evidence_id for i in items}) != len(items):
        raise ValueError("Duplicate evidence handle")
    if any(i.scope not in packet["eligible_scopes"] for i in items):
        raise ValueError("Evidence lies outside the permitted scopes")
    return EvidencePacket(**{**packet, "turn_key": TurnKey(**turn_key), "items": items})
