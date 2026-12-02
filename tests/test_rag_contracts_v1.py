import copy
import json
import unittest
from pathlib import Path

FIXTURE = Path(__file__).parent / "fixtures/voice_rag/contracts/v1.json"


class Contracts(unittest.TestCase):
    def test_packet_round_trip_and_invalid_authority(self):
        from integrations.me4 import rag_contracts as contract

        fixture = json.loads(FIXTURE.read_bytes())
        key, packet = fixture["turn_key"], fixture["packet"]
        self.assertEqual(contract.validate_packet(packet, key).wire(), packet)
        for field, value in (("version", 2), ("source_verified", False),
                             ("eligible_scopes", ["foreign"]), ("packet_id", "x" * 131072)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                contract.validate_packet({**packet, field: value}, key)
        bad = copy.deepcopy(packet)
        bad["turn_key"]["owner_scope"] = "foreign"
        with self.assertRaises(ValueError):
            contract.validate_packet(bad, key)

    def test_false_scope_label_and_path_traversal_are_rejected(self):
        from integrations.me4.rag_contracts import validate_packet

        f = json.loads(FIXTURE.read_bytes())
        for name in ("versions/2025/theory.md", "versions/2026/../private.md"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                p = copy.deepcopy(f["packet"])
                p["items"][0]["source_id"] = name
                validate_packet(p, f["turn_key"])
