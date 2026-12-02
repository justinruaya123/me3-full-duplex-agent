import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from test_rag_token_budget_v1 import TokenFixture


class ViDoRePackTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.pages = self.root / 'markdown'
        self.pages.mkdir()
        for name, text in [('page-a', 'The juniper beacons have a copper frame.'),
                           ('page-b', 'Separate filing rules govern payroll.')]:
            (self.pages / f'{name}.md').write_text(text)
        self.pages_map = self.root / 'pages.jsonl'
        self.pages_map.write_text('\n'.join(json.dumps({
            'page_id': name, 'path': name + '.md',
            'sha256': hashlib.sha256((self.pages / (name + '.md')).read_bytes()).hexdigest(),
        }) for name in ('page-a', 'page-b')))
        self.queries = self.root / 'queries.jsonl'
        self.queries.write_text('{"_id":"q1","text":"juniper beacons","language":"en"}\n'
                                '{"_id":"f1","text":"exemple","language":"fr"}\n')
        self.qrels = self.root / 'qrels.tsv'
        self.qrels.write_text('query-id\tcorpus-id\tscore\nq1\tpage-a\t2\nf1\tpage-b\t1\n')

    def run_eval(self):
        from benchmarks.voice_rag.vidore import evaluate
        return evaluate(self.pages, self.pages_map, self.queries, self.qrels,
                        model=TokenFixture(), dataset='synthetic', revision='fixture-1')

    def test_scores_only_english_and_only_mapped_original_pages(self):
        (self.pages / 'leaked-labels.md').write_text('juniper beacons answer key')
        report = self.run_eval()
        self.assertEqual(report['indexed_pages'], 2)
        self.assertEqual(report['english_queries'], 1)
        self.assertEqual(report['errors'], 0)
        self.assertEqual(report['candidate']['ndcg_at_10'], 1)
        self.assertEqual(report['served']['recall_at_4'], 1)
        self.assertEqual(report['dataset_revision'], 'fixture-1')
        self.assertNotIn('juniper', json.dumps(report))
        self.assertFalse(report['matched_historical_query_count'])

    def test_changed_page_or_unknown_judged_page_fails(self):
        contents = (self.pages / 'page-a.md').read_bytes()
        (self.pages / 'page-a.md').write_bytes(contents + b'changed')
        with self.assertRaisesRegex(ValueError, 'digest'):
            self.run_eval()
        (self.pages / 'page-a.md').write_bytes(contents)
        self.qrels.write_text('q1 0 nonexistent 1\n')
        with self.assertRaisesRegex(ValueError, 'unknown page'):
            self.run_eval()
