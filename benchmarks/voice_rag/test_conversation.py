import unittest

from benchmarks.voice_rag import conversation


class ScoringTests(unittest.TestCase):
    def test_same_phrase_attached_to_another_file_is_not_supported(self):
        items = [{"source": "S1", "file": "manual.md", "text": "limit 42 kPa"},
                 {"source": "S2", "file": "slides.md", "text": "limit 42 kPa"}]
        gold = {"manual.md": "42 kPa"}
        speech = [{"evidence_ids": ["S2"], "text": "limit 42 kPa"}]
        self.assertEqual(conversation.score_support(gold, items, speech), 0)
        speech[0]["evidence_ids"] = ["S1"]
        self.assertEqual(conversation.score_support(gold, items, speech), 1)
