"""Offline contract checks for the explicitly selected hosted text encoder."""

import json
import math
import os
import unittest
from unittest.mock import patch

from me3 import file_embeddings as encoder


class EmbeddingTests(unittest.TestCase):
    def setUp(self):
        key = patch.dict(os.environ, {"OPENAI_API_KEY": "fixture-api-key"})
        key.start()
        self.addCleanup(key.stop)
        tls = patch.object(encoder.http.client, "HTTPSConnection", autospec=True)
        self.tls = tls.start()
        self.addCleanup(tls.stop)
        self.connection = self.tls.return_value
        self.response = self.connection.getresponse.return_value
        self.response.status = 200

    def test_batched_https_request_and_ordered_normalized_results(self):
        def respond(limit):
            method, route = self.connection.request.call_args.args[:2]
            kwargs = self.connection.request.call_args.kwargs
            self.assertEqual((method, route), ("POST", "/v1/embeddings"))
            self.assertEqual(
                kwargs["headers"]["Authorization"], "Bearer fixture-api-key"
            )
            payload = json.loads(kwargs["body"])
            self.assertEqual(payload["model"], "text-embedding-3-large")
            self.assertEqual(payload["dimensions"], 512)
            self.assertEqual(payload["encoding_format"], "float")
            self.assertLessEqual(len(payload["input"]), 32)
            records = []
            for i, text in enumerate(payload["input"]):
                received.append(text)
                values = [0.0] * 512
                values[i] = 3.0
                records.append({"index": i, "embedding": values})
            return json.dumps({"data": list(reversed(records))}).encode()

        received = []
        self.response.read.side_effect = respond
        inputs = ["𝛽" * 3000] + [f"document {i}" for i in range(32)]
        vectors = encoder.embed(inputs)
        self.assertEqual(len(vectors), len(inputs))
        self.assertEqual(received[1:], inputs[1:])
        self.assertTrue(inputs[0].startswith(received[0]))
        self.assertTrue(0 < len(received[0].encode()) <= 8000)
        self.assertEqual(vectors[1][1], 1.0)
        self.assertEqual(vectors[-1][0], 1.0)
        self.assertTrue(all(math.isclose(math.hypot(*v), 1) for v in vectors))
        self.assertEqual(self.connection.request.call_count, 2)
        self.assertEqual(self.tls.call_args.args, ("api.openai.com",))

    def test_rejects_malformed_or_unusable_vectors(self):
        valid = [1.0] * 512
        cases = [
            [],
            [{"index": 0, "embedding": valid}] * 2,
            [{"index": 1, "embedding": valid}],
            [{"index": False, "embedding": valid}],
            [{"index": 0, "embedding": [0] * 512}],
            [{"index": 0, "embedding": valid[:-1]}],
            [{"index": 0, "embedding": [False] + valid[1:]}],
            [{"index": 0, "embedding": [float("nan")] + valid[1:]}],
            [{"index": 0, "embedding": [float("inf")] + valid[1:]}],
            [{"index": 0, "embedding": ["private response text"] + valid[1:]}],
        ]
        for records in cases:
            with self.subTest(case=cases.index(records)):
                self.response.read.return_value = json.dumps({"data": records}).encode()
                with self.assertRaises(ValueError) as error:
                    encoder.embed(["private request text"])
                self.assertNotIn("private", str(error.exception))

    def test_http_errors_are_bounded_and_private_and_never_redirect(self):
        for status in (302, 401, 429, 503):
            self.response.status = status
            with self.subTest(status=status), self.assertRaises(ValueError) as error:
                encoder.embed(["private request text"])
            self.assertIn(str(status), str(error.exception))
        self.assertEqual(self.connection.request.call_count, 4)
        self.assertEqual(self.connection.close.call_count, 4)
        self.response.read.assert_not_called()

    def test_network_error_hides_secrets_and_closes_connection(self):
        self.connection.request.side_effect = OSError("fixture-api-key")
        with self.assertRaises(ValueError) as error:
            encoder.embed(["private request text"])
        self.assertNotIn("fixture-api-key", str(error.exception))
        self.connection.close.assert_called_once()

    def test_no_request_for_empty_batch_invalid_text_or_missing_key(self):
        self.assertEqual(encoder.embed([]), [])
        for texts, error in (
            (["  "], ValueError),
            ([123], TypeError),
            ("one string", TypeError),
        ):
            with self.assertRaises(error):
                encoder.embed(texts)
        with (
            patch.dict(os.environ, {"OPENAI_API_KEY": ""}),
            self.assertRaisesRegex(ValueError, "OPENAI_API_KEY"),
        ):
            encoder.embed(["private request text"])
        self.tls.assert_not_called()
