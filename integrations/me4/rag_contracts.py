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
    for item in items:
        if ("\\" in item.source_id or item.source_id[1:2] == ":" or
                any(part in {"", ".", ".."} for part in item.source_id.split("/")) or
                (item.scope != "." and item.source_id != item.scope and
                 not item.source_id.startswith(item.scope + "/"))):
            raise ValueError("Source path lies outside its granted scope")
    return EvidencePacket(**{**packet, "turn_key": TurnKey(**turn_key), "items": items})


def validate_grounding(grounding, packet, presentation_speech, *, terminal=False):
    """Validate identity and cited span membership. The host reopens sources separately."""
    validate_packet(packet, packet["turn_key"])
    fields = {"version", "packet_id", "turn_key", "generation", "records"}
    if type(grounding) is not dict or set(grounding) != fields:
        raise ValueError("Invalid grounded wrapper")
    if any(grounding[k] != packet[k] for k in fields - {"records"}):
        raise ValueError("Grounded record belongs to another packet")
    validate(grounding["turn_key"], "TurnKey")
    if type(grounding["version"]) is not int:
        raise ValueError("Invalid grounded version")
    if not packet["items"] or packet["missing_roles"] or (
        set(packet["required_roles"]) - {i["role"] for i in packet["items"]}
    ):
        raise ValueError("Insufficient evidence coverage")
    records = grounding["records"]
    if type(records) is not list or not 1 <= len(records) <= 8 or len(records) != len(presentation_speech):
        raise ValueError("Invalid number of grounded records")
    allowed = {(i["evidence_id"], span) for i in packet["items"] for span in i["span_ids"]}
    seen = set()
    for record, speech in zip(records, presentation_speech, strict=True):
        if type(record) is not dict or set(record) != {"segment_id", "speech", "claim_type", "support"}:
            raise ValueError("Invalid grounded record fields")
        segment = record["segment_id"]
        if not isinstance(segment, str) or not segment.strip() or len(segment.encode()) > 128 or segment in seen:
            raise ValueError("Invalid or duplicate grounded segment")
        seen.add(segment)
        if record["speech"] != speech or record["claim_type"] not in {"source_claim", "derived"}:
            raise ValueError("Invalid speech or claim type for grounded answer")
        refs = record["support"]
        if type(refs) is not list or not 1 <= len(refs) <= 16 or any(
            type(r) is not dict or set(r) != {"evidence_id", "span_id"}
            or not all(isinstance(v, str) for v in r.values()) for r in refs
        ):
            raise ValueError("Invalid support handles")
        pairs = {(r["evidence_id"], r["span_id"]) for r in refs}
        if len(pairs) != len(refs) or not pairs <= allowed:
            raise ValueError("Ungrounded support handle")
        cited = speech.get("evidence_ids") if isinstance(speech, dict) else None
        if type(cited) is not list or not all(isinstance(i, str) for i in cited) or (
            set(cited) != {e for e, _ in pairs} or len(set(cited)) != len(cited)
        ):
            raise ValueError("Speech citations differ from support handles")
    if terminal:
        cited_ids = {ref["evidence_id"] for record in records for ref in record["support"]}
        cited_roles = {item["role"] for item in packet["items"] if item["evidence_id"] in cited_ids}
        if not set(packet["required_roles"]) <= cited_roles:
            raise ValueError("Terminal speech omitted a requested evidence role")
    return grounding
