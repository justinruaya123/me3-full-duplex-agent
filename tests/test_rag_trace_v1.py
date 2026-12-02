import io
import json
import unittest
import time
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


    async def test_only_current_turn_records_software_delivery_and_queue_latency(self):
        from integrations.me4.rag_execution import RetrievalExecutor, warm_model
        received = []
        key = {"revision":2}
        worker = RetrievalExecutor(on_started=lambda current, wait: received.append((current, wait)))
        self.addAsyncCleanup(worker.close)
        # Missing optional assets fail after admission; the worker still observed this request.
        with self.assertRaises((OSError, ValueError)):
            await worker.run(key, time.monotonic()+4, warm_model, "/no-such-synthetic-model")
        self.assertEqual(received[0][0], key)
        self.assertGreater(received[0][1], 0)

    async def test_packet_trace_keeps_only_opaque_support_ids_and_outcome(self):
        from integrations.me4.rag_trace import TurnTrace
        sink = io.StringIO()
        trace = TurnTrace(sink, "session", "private owner", 3, None)
        trace.packet({
            "packet_id":"a"*32, "generation":"b"*32, "query_scope_fingerprint":"c"*64,
            "items":[{"source_id":"private-name.md", "source_digest":"d"*64, "span_ids":["e"*64]}],
        }, configured_provider=False)
        trace.abstention("no_match")
        data = sink.getvalue()
        self.assertNotIn("private", data)
        self.assertIn("e"*64, data)
        rows = [json.loads(line) for line in data.splitlines()]
        self.assertEqual(rows[0]["inference"], "local_extractive")
        self.assertEqual(rows[-1]["reason"], "no_match")
