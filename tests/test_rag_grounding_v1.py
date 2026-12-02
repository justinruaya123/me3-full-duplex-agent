import copy
import json
import unittest

from test_rag_contracts_v1 import FIXTURE
from integrations.me4 import rag_contracts


class Grounding(unittest.TestCase):
    def test_support_must_belong_to_exact_served_item(self):
        f = json.loads(FIXTURE.read_bytes())
        g, p, speech = f["grounding"], f["packet"], f["presentation"]["speech"]
        self.assertTrue(hasattr(rag_contracts, "validate_grounding"))
        rag_contracts.validate_grounding(g, p, speech)
        for field, value in (("packet_id", "old"), ("generation", "unrelated")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                rag_contracts.validate_grounding({**g, field: value}, p, speech)
        bad = copy.deepcopy(g)
        bad["records"][0]["support"][0]["span_id"] = "other"
        with self.assertRaises(ValueError):
            rag_contracts.validate_grounding(bad, p, speech)

    def test_nonfactual_label_cannot_smuggle_ungrounded_speech(self):
        f = json.loads(FIXTURE.read_bytes())
        g = f["grounding"]
        g["records"][0].update(claim_type="nonfactual", support=[])
        self.assertTrue(hasattr(rag_contracts, "validate_grounding"))
        with self.assertRaises(ValueError):
            rag_contracts.validate_grounding(g, f["packet"], f["presentation"]["speech"])
