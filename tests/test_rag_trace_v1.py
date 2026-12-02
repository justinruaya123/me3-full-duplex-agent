import io
import json
import unittest
from unittest.mock import patch

from integrations.me4 import backend


class TraceTests(unittest.IsolatedAsyncioTestCase):
    async def test_trace_uses_one_turn_key_and_hides_private_payloads(self):
        stream = io.StringIO()
        with patch.object(backend, "worker", return_value=object()):
            host = backend.Host({})
        host.trace_sink = stream
        with patch.object(backend, "emit"):
            await host.answer({"revision": 7, "epoch": 2, "text": "/files PRIVATE_PHRASE",
                               "history": [{"api_key": "NEVER_LOG"}]})
        rows = [json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertGreaterEqual(len(rows), 2)
        self.assertEqual(len({row["turn"] for row in rows}), 1)
        self.assertEqual(rows[0]["stage"], "turn_commit")
        self.assertEqual(rows[0]["revision"], 7)
        self.assertEqual(sorted(row["monotonic_ns"] for row in rows),
                         [row["monotonic_ns"] for row in rows])
        self.assertNotIn("PRIVATE_PHRASE", stream.getvalue())
        self.assertNotIn("NEVER_LOG", stream.getvalue())
