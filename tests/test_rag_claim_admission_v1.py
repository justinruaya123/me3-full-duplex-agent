import unittest

from integrations.me4.rag_draft import extractive, validate_claim


def item(text, number=1, provenance='native'):
    return {'source': f'S{number}', 'span_id': str(number), 'text': text, 'provenance': provenance}


def claim(text, sources, *, kind='source_claim', fallback=None):
    return {'claim_type': kind, 'support': [
        {'evidence_id': s['source'], 'span_id': s['span_id']} for s in sources
    ], 'speech': {'text': text, 'text_without_visual': fallback, 'evidence_ids': [s['source'] for s in sources]}}


class ClaimAdmissionTests(unittest.TestCase):
    def rejects(self, text, sources, **options):
        with self.assertRaises(ValueError):
            validate_claim(claim(text, sources, **options), sources)

    def test_normal_claim_preserves_relations_qualifiers_and_boundaries(self):
        src = [item('Water freezes before wax. Ice floats.')]
        validate_claim(claim('Water freezes before wax.', src), src)
        for text in ['Wax freezes before water.', 'Water floats.', 'Freezes before wax.']:
            self.rejects(text, src)
        self.rejects('Ice floats.', [item('Ice floats. Only under the stated test conditions.')])
        self.rejects('It is stable.', [item('Unless it is cold, it is stable.')])
        self.rejects('Water freezes before wax.', src, fallback='Wax freezes before water.')
        self.rejects('Pressure is 3.1 kPa.', [item('Pressure is 31 kPa.')])
        self.rejects('The signal is 31 MV.', [item('The signal is 31 mV.')])

    def test_ocr_requires_its_label_and_native_source_cannot_attest_to_pixels(self):
        ocr = [item('NORTH SOUTH', provenance='ocr')]
        self.rejects('NORTH SOUTH', ocr)
        self.rejects('The OCR reads: SOUTH NORTH', ocr)
        self.rejects('The OCR reads: NORTH points to SOUTH.', ocr)
        self.rejects('[Image-only page]', [item('[Image-only page]')])
        self.rejects('The OCR reads: NORTH SOUTH', [item('NORTH SOUTH')])
        validate_claim(extractive(ocr)['records'][0], ocr)

    def test_derived_claim_requires_exact_arithmetic_and_each_literal_operand(self):
        src = [item('Channel A reads −1.25 mV.'), item('Channel B reads 2.50 mV.', 2)]
        for op, answer in [('plus', '1.25'), ('minus', '-3.75')]:
            text = f'Calculated: -1.25 mV {op} 2.50 mV equals {answer} mV.'
            validate_claim(claim(text, src, kind='derived'), src)
        for text in ('Channel A reads −1.25 mV.',
                     'Calculated: -1.25 mV plus 2.50 mV equals 3.75 mV.',
                     'Calculated: 1.25 mV plus 2.50 mV equals 3.75 mV.',
                     'Calculated: -1.25 mV plus 2.50 V equals 1.25 V.',
                     'Calculated: -1.25 mV plus -1.25 mV equals -2.50 mV.'):
            self.rejects(text, src, kind='derived')

    def test_derived_claim_rejects_unread_operand_ocr_and_unstated_unit_conversion(self):
        normal = 'Calculated: 10 kPa minus 4 kPa equals 6 kPa.'
        self.rejects(normal, [item('Peak is 110 kPa. Minimum is 4 kPa.')], kind='derived')
        self.rejects(normal, [item('Peak is 10 kPa/s. Minimum is 4 kPa.')], kind='derived')
        self.rejects(normal, [item('Peak is below 10 kPa. Minimum is 4 kPa.')], kind='derived')
        self.rejects(normal, [item('Peak is 10 kPa. Minimum is 4 kPa.', provenance='ocr')], kind='derived')
        self.rejects(normal, [item('Peak is 10 kPa. Minimum is 4 kPa.'), item('Unrelated record.', 2)], kind='derived')

    def test_fragments_from_distinct_sources_do_not_form_a_new_source_statement(self):
        self.rejects('Water freezes before wax.', [item('Water freezes before'), item('wax.', 2)])
