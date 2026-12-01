import unittest

from integrations.me4.live import DelegatedTranscript


class LiveBoundaryTests(unittest.TestCase):
    def test_late_qualifier_requires_fresh_confirmation(self):
        transcript = DelegatedTranscript()
        transcript.fragment("a", 100, 200, "Search")
        proposal = transcript.offer("d1", 210)
        transcript.fragment("b", 220, 350, " only in my files.")
        self.assertIsNone(transcript.confirm(proposal))
        updated = transcript.offer("d2", 360)
        self.assertEqual(transcript.confirm(updated), ("d2", "Search only in my files."))
        self.assertIsNone(transcript.confirm(updated))

    def test_stale_id_and_previous_request_are_not_reused(self):
        transcript = DelegatedTranscript()
        transcript.fragment("a", 0, 200, "One")
        first = transcript.offer("d1", 300)
        transcript.confirm(first)
        self.assertIsNone(transcript.offer("d1", 301))
        self.assertIsNone(transcript.offer("d2", 100))
        transcript.fragment("b", 501, 600, "Two")
        self.assertEqual(transcript.confirm(transcript.offer("d3", 650)), ("d3", "Two"))
