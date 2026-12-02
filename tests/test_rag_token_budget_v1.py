import hashlib
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from integrations.me4.files_intake import refresh
from me3.file_collection import open_collection


class TokenFixture:
    """One non-space codepoint per token makes punctuation expensive."""
    MODEL = 'fixture-mini'
    DIMENSIONS = 2
    BATCH_SIZE = 4
    fingerprint = 'tokenizer-a'
    max_tokens = 256

    def __init__(self):
        self.inputs = []

    def token_offsets(self, text):
        return [m.span() for m in re.finditer(r'\S', text)]

    def token_count(self, text):
        return len(self.token_offsets(text)) + 2

    def embed(self, texts):
        self.inputs.extend(texts)
        return [[1, 0] for _ in texts]


class TokenIndexTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.files, self.cache = root / 'source', root / 'index'
        self.files.mkdir()
        self.model = TokenFixture()

    def test_long_metadata_does_not_remove_tail_or_math_qualification(self):
        name = 'very-long-name-' * 14 + '.md'
        source = 'Assume μ > 0.\n' + 'x + y ≤ 0; ' * 100 + '\nOnly if pressure is not −12 kPa.'
        (self.files / name).write_bytes(b'\xef\xbb\xbf' + source.replace('\n', '\r\n').encode())
        refresh(self.files, self.cache, self.model, ocr=False)
        self.assertLessEqual(max(map(self.model.token_count, self.model.inputs)), 256)
        self.assertTrue(any('not −12 kPa' in text for text in self.model.inputs))
        with open_collection(self.files, self.cache) as collection:
            hit = collection.search('pressure')[0]
            self.assertEqual(hit['canonical_sha256'], hashlib.sha256(source.encode()).hexdigest())
            self.assertEqual(source.encode()[hit['start_byte']:hit['end_byte']].decode(), hit['text'])
            self.assertEqual(hit['provenance'], 'native')

    def test_encoder_change_rebuilds_and_forbids_old_vector_reuse(self):
        (self.files / 'notes.md').write_text('Exact theorem assumptions.')
        first = refresh(self.files, self.cache, self.model, ocr=False)
        self.model.inputs.clear()
        self.model.fingerprint = 'tokenizer-b'
        second = refresh(self.files, self.cache, self.model, ocr=False)
        self.assertNotEqual(first['generation'], second['generation'])
        self.assertGreater(len(self.model.inputs), 0)
        with open_collection(self.files, self.cache) as collection:
            self.model.fingerprint = 'tokenizer-a'
            with self.assertRaisesRegex(ValueError, 'rebuild'):
                collection.parent_hits('theorem', embedder=self.model)

    def test_ocr_tail_is_locatable_but_never_a_native_quotation(self):
        (self.files / 'scan.pdf').write_bytes(b'fixture source only')
        terms = 'ngram ' * 111 + 'terminalglyph −71'
        with patch('me3.file_visual.pages', return_value=[(1, '[Image-only page]')]):
            refresh(self.files, self.cache, self.model, ocr=False, saved_ocr={
                hashlib.sha256(b'fixture source only').hexdigest(): [terms],
            })
            self.assertLessEqual(max(map(self.model.token_count, self.model.inputs)), 256)
            self.assertTrue(any('terminalglyph' in text for text in self.model.inputs))
            with open_collection(self.files, self.cache) as collection:
                hit = collection.search('terminalglyph')[0]
                self.assertEqual(hit['provenance'], 'ocr')
                self.assertIn('terminalglyph', hit['text'])
                self.assertEqual(hit['page'], 1)
