from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from me3.file_collection import build, open_collection


class PackingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(self.tmp) / 'source'
        self.cache = Path(self.tmp) / 'cache'
        self.root.mkdir()

    def put(self, name, body):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(body)

    def test_matched_tail_and_both_roles_survive_with_real_byte_handles(self):
        from integrations.me4.rag_retrieval import retrieve, verify_evidence

        lead = ('Known calibration baseline. ' * 20 + '\n') * 6
        tail = '\nPressure (kPa) | Response\n−12 | resonance does not widen\n'
        for n in range(5):
            self.put(f'slides/near{n}.txt', lead + tail)
        self.put('reference/book.md', 'Resonance width is 4 μm, provided pressure is stable.')
        build(self.root, self.cache, ocr=False)
        with open_collection(self.root, self.cache) as c:
            plan = [('resonance widen', 'slides'), ('resonance width', 'reference')]
            result = retrieve(c, plan, required_roles=['slides', 'reference'])
            self.assertFalse(result.missing_roles)
            self.assertLessEqual(result.tokens, 2400)
            self.assertLessEqual(len(result.items), 4)
            self.assertEqual(result.items, retrieve(c, plan, required_roles=['slides', 'reference']).items)
            book = next(i for i in result.items if i['role'] == 'reference')
            slide = next(i for i in result.items if i['role'] == 'slides')
            self.assertIn('4 μm', book['text'])
            self.assertIn('Pressure (kPa)', slide['text'])
            self.assertIn('does not widen', slide['text'])
            for i in result.items:
                self.assertEqual((self.root / i['file']).read_bytes()[i['start_byte']:i['end_byte']].decode(), i['text'])
            verify_evidence(c, result.items, directories=['slides', 'reference'])

    def test_delivered_diagram_anchor_bypasses_search_but_checks_scope(self):
        from integrations.me4.rag_retrieval import retrieve
        self.put('slides/diagram.pdf', 'synthetic')
        pages = [(1, 'Figure 1. Two rays widen while crossing the lens.')]
        with patch('me3.file_visual.pages', return_value=pages):
            build(self.root, self.cache, ocr=False)
            with open_collection(self.root, self.cache) as c:
                refs = c.page_refs('slides/diagram.pdf', 1)
                with patch.object(c, '_ranked_rows', side_effect=AssertionError('ranked')):
                    packed = retrieve(c, [('Why does it widen?', 'slides')], anchors=refs, visual_required=True)
                    self.assertEqual(packed.items[0]['page'], 1)
                    with self.assertRaisesRegex(ValueError, 'scope'):
                        retrieve(c, [('widen', 'reference')], anchors=refs, visual_required=True)

    def test_dense_hits_with_only_scope_words_do_not_satisfy_missing_role(self):
        from integrations.me4.rag_retrieval import retrieve
        from test_rag_token_budget_v1 import TokenFixture
        m = TokenFixture()
        self.put('reference/index.txt', 'Reference textbook. Eggs and bacon.')
        build(self.root, self.cache, ocr=False, embedder=m)
        with open_collection(self.root, self.cache) as c:
            packed = retrieve(c, [('Explain quasar from the reference textbook', 'reference')], embedder=m, required_roles=['reference'])
            self.assertEqual(packed.items, [])
            self.assertEqual(list(packed.missing_roles), ['reference'])

    def test_continued_table_reserves_preceding_header_and_fails_if_it_cannot_fit(self):
        from integrations.me4.rag_retrieval import retrieve
        self.put('slides/table.pdf', 'synthetic')
        pages = [
            (1, 'Table 3\nMode | Duration (μs)\n----- | ---------\nIdle | 11'),
            (2, 'Table 3 (continued)\nBoost | −17\nThe pulse does not repeat.'),
        ]
        def extracted(name, data, number=None):
            return pages if number is None else [pages[number - 1]]

        with patch('me3.file_visual.pages', side_effect=extracted):
            build(self.root, self.cache, ocr=False)
            with open_collection(self.root, self.cache) as c:
                plan = [('What is the Boost duration?', 'slides')]
                p = retrieve(c, plan, anchors=c.page_refs('slides/table.pdf', 2))
                self.assertEqual({i['page'] for i in p.items}, {1, 2})
                self.assertIn('Duration (μs)', ''.join(i['text'] for i in p.items))
                p = retrieve(c, plan, anchors=c.page_refs('slides/table.pdf', 2), token_budget=35)
                self.assertEqual(p.items, [])
                self.assertEqual(p.reason, 'budget_exhausted')

    def test_section_anchor_is_reusable_after_ranked_retrieval(self):
        from integrations.me4.rag_retrieval import retrieve
        self.put('reference/book.md', 'A ray widens through lens B.')
        build(self.root, self.cache, ocr=False)
        with open_collection(self.root, self.cache) as c:
            plan = [('lens', 'reference')]
            first = retrieve(c, plan)
            second = retrieve(c, [('explain that step', 'reference')], anchors=[first.items[0]['ref']])
            self.assertEqual(second.items[0]['span_id'], first.items[0]['span_id'])

    def test_figure_role_requires_spatial_evidence_and_two_roles_must_both_be_present(self):
        from integrations.me4.rag_retrieval import retrieve
        self.put('slides/figure.md', 'A paragraph about the prism.')
        self.put('slides/rays.pdf', 'synthetic')
        pages = [(1, 'Figure 1. A prism bends incident rays toward the base.')]
        with patch('me3.file_visual.pages', return_value=pages):
            build(self.root, self.cache, ocr=False)
            with open_collection(self.root, self.cache) as c:
                packet = retrieve(c, [('prism', 'slides')], required_roles=['slides', 'diagram'], visual_required=True)
                self.assertFalse(packet.missing_roles)
                self.assertTrue(all(i['page'] for i in packet.items if i['role'] == 'diagram'))
                self.assertEqual({i['role'] for i in packet.items}, {'slides', 'diagram'})

    def test_early_header_is_kept_for_late_markdown_table_row(self):
        from integrations.me4.rag_retrieval import retrieve
        header = 'Mode | Delay (ns)\n--- | ---\n'
        rows = ''.join(f'sequence {n} | {n+10}\n' for n in range(400))
        self.put('slides/limits.md', header + rows + 'Receiver | −209\n')
        build(self.root, self.cache, ocr=False)
        with open_collection(self.root, self.cache) as c:
            p = retrieve(c, [('Receiver', 'slides')])
            self.assertTrue(p.items)
            self.assertTrue(any('Delay (ns)' in i['text'] for i in p.items))
            self.assertTrue(any('Receiver | −209' in i['text'] for i in p.items))

    def test_stage_clocks_are_opt_in_and_report_durations_without_text(self):
        from integrations.me4.rag_retrieval import retrieve, verify_evidence
        from test_rag_token_budget_v1 import TokenFixture
        model = TokenFixture()
        self.put('notes.txt', 'Synthetic quantity is −7 μs.')
        build(self.root, self.cache, ocr=False, embedder=model)
        with open_collection(self.root, self.cache) as c:
            plain = retrieve(c, [('quantity', None)], embedder=model)
            self.assertEqual(plain.stage_ns, {})
            p = retrieve(c, [('quantity', None)], embedder=model, trace=True)
            self.assertEqual(set(p.stage_ns), {
                'query_embedding', 'candidate_search', 'anchored_read', 'source_verification',
            })
            self.assertTrue(all(type(v) is int and v >= 0 for v in p.stage_ns.values()))
            before = p.stage_ns['source_verification']
            verify_evidence(c, p.items, stage_ns=p.stage_ns)
            self.assertGreater(p.stage_ns['source_verification'], before)

    def test_named_file_filters_before_both_rankings_and_needs_topical_body(self):
        from integrations.me4.rag_retrieval import retrieve
        from test_rag_token_budget_v1 import TokenFixture
        model = TokenFixture()
        self.put('office/payroll.txt', 'The pressure rating is 812 kPa.')
        self.put('slides/lens.md', 'The prism center is red.')
        build(self.root, self.cache, ocr=False, embedder=model)
        with open_collection(self.root, self.cache) as c:
            for encoder in (None, model):
                with self.subTest(hybrid=encoder is not None):
                    for question in ('According to lens.md, what is the pressure rating?',
                                     'What does "slides/lens.md" say about payroll?'):
                        self.assertFalse(retrieve(c, [(question, None)], embedder=encoder,
                                                  filename='slides/lens.md').items)
                    items = retrieve(c, [('What color is the prism in lens.md?', None)],
                                     embedder=encoder, filename='slides/lens.md').items
                    self.assertEqual([i['file'] for i in items], ['slides/lens.md'])
                    self.assertFalse(retrieve(c, [('pressure', None)], embedder=encoder,
                                              filename='missing.pdf').items)
                    with self.assertRaisesRegex(ValueError, 'scope'):
                        retrieve(c, [('pressure', None)], filename='slides/lens.md',
                                 anchors=[c.candidates('pressure')[0]])

    def test_explicit_file_comparison_reserves_each_filename_or_marks_insufficiency(self):
        from integrations.me4.rag_retrieval import retrieve
        self.put('files/first.md', 'Pressure is 19 kPa.')
        self.put('files/second.md', 'Pressure is 22 kPa.')
        self.put('files/unrelated.md', 'Remarks about geometry.')
        self.put('files/outside.md', 'Pressure is 991 kPa.')
        build(self.root, self.cache, ocr=False)
        with open_collection(self.root, self.cache) as c:
            files = ['files/first.md', 'files/second.md']
            q = 'Compare pressure in first.md and second.md.'
            packet = retrieve(c, [(q, 'files')], filenames=files)
            self.assertEqual({i['file'] for i in packet.items}, set(files))
            self.assertIsNone(packet.reason)
            p = retrieve(c, [('Compare pressure in first.md and unrelated.md', 'files')],
                         filenames=[files[0], 'files/unrelated.md'])
            self.assertEqual(p.reason, 'missing_role')
