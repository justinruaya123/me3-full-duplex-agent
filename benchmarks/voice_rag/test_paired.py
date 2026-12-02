import unittest

from benchmarks.voice_rag import paired


class PairedScoringTests(unittest.TestCase):
    def test_family_bootstrap_keeps_losses_and_paired_units(self):
        rows = [{"id": "Elm-0", "supported_answer": False, "gold_roles": 1},
                {"id": "Fir-0", "supported_answer": True, "gold_roles": 1}]
        changed = [{**row, "supported_answer": True} for row in rows]
        stat = paired.summarize(rows, changed, lambda row: row["supported_answer"])
        self.assertEqual((stat["gained"], stat["lost"], stat["pairs"]), (1, 0, 2))
        self.assertEqual(stat["difference_pp"], 50)
        with self.assertRaises(ValueError):
            paired.summarize(rows, changed[:1], lambda row: row["supported_answer"])
