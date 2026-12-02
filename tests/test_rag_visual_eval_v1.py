import unittest


class VisualEvalTests(unittest.TestCase):
    def test_numeric_or_identifier_drift_never_scores_a_verified_ocr_answer(self):
        from benchmarks.voice_rag.visual_eval import grade_ocr

        expected = {'identifier': 'BRX-8401', 'quantity': '-12 kPa', 'file': 'a.png'}
        for text, source in [('BRX-8401 threshold is 12 kPa', 'a.png'),
                             ('BRX-8410 threshold is -12 kPa', 'a.png'),
                             ('BRX-8401 threshold is -12 mV', 'a.png'),
                             ('BRX-8401 threshold is -12 kPa', 'b.png')]:
            result = grade_ocr(expected, 'answer', 'The OCR reads: ' + text,
                               [{'file': source, 'provenance': 'ocr', 'text': text}])
            self.assertEqual(result, 'unsupported')
        value = 'BRX-8401 threshold is −12 kPa'
        item = {'file': 'a.png', 'provenance': 'ocr', 'text': value}
        self.assertEqual(grade_ocr(expected, 'answer', 'The OCR reads: ' + value, [item]), 'verified')
        self.assertEqual(grade_ocr(expected, 'clarification', '', []), 'abstained')
        self.assertEqual(grade_ocr(expected, 'answer', value, [dict(item, provenance='native')]), 'unsupported')

    def test_spatial_queries_require_explicit_visual_abstention_in_local_profile(self):
        from benchmarks.voice_rag.visual_eval import grade_arrow

        self.assertEqual(grade_arrow('clarification', 'visual_unavailable'), 'visual_abstention')
        self.assertEqual(grade_arrow('clarification', 'no_match'), 'unlocated')
        self.assertEqual(grade_arrow('answer', None), 'unsupported')

    def test_positive_expected_value_is_not_a_suffix_of_different_reading(self):
        from benchmarks.voice_rag.visual_eval import grade_ocr
        expected = {'identifier': 'BRX-8410', 'quantity': '19 kPa', 'file': 'b.png'}
        for text in ('BRX-8410 threshold: -19 kPa', 'BRX-8410 threshold: 119 kPa',
                     'BRX-84100 threshold: 19 kPa', 'BRX-8410 threshold: 19 kPax'):
            item = {'file': 'b.png', 'provenance': 'ocr', 'text': text}
            self.assertEqual(grade_ocr(expected, 'answer', 'The OCR reads: ' + text, [item]), 'unsupported')
