import base64
import hashlib
import io
import json
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

from integrations.me4 import backend, rag_host
from me3.file_collection import build, open_collection


def panel(path, right):
    page = Image.new('RGB', (160, 80), 'white')
    draw = ImageDraw.Draw(page)
    draw.line((40, 40, 120, 40), fill='black', width=3)
    tip, base = (122, 95) if right else (38, 65)
    draw.polygon([(tip, 40), (base, 26), (base, 54)], fill='black')
    page.save(path)


class ImageReaderFixture:
    def __init__(self):
        self.calls = []
        self.override = {}
        self.change = None
        self.available = True

    async def stream(self, prompt, *, images):
        if not self.available:
            raise ValueError('Configured foreground does not accept images')
        request = json.loads(prompt)
        assert 'evidence' not in request
        assert len(images) == 1
        jpeg = base64.b64decode(images[0]['data'], validate=True)
        image = Image.open(io.BytesIO(jpeg)).convert('L')
        # The two fixtures differ only in their pixels. Compare ink where
        # each arrowhead would fill the area above the horizontal shaft.
        direction = 'right' if image.getpixel((99, 31)) < image.getpixel((61, 31)) else 'left'
        self.calls.append(hashlib.sha256(jpeg).hexdigest())
        if self.change:
            self.change()
        yield json.dumps({'inspection_id': request['inspection_id'],
                          'direction': direction, **self.override})


class ArrowObservationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(tmp) / 'files'
        self.root.mkdir()
        self.file = self.root / 'panel.png'
        panel(self.file, True)
        self.cache = Path(tmp) / 'cache'
        build(self.root, self.cache, ocr=False)
        env = {'ME3_LECTURE_SOURCE': str(self.root), 'ME3_LECTURE_CACHE': str(self.cache),
               'ME4_RAG_MODEL_EVIDENCE': '1', 'ME4_RAG_VISUAL_DEADLINE_MS': '3000'}
        with patch.object(backend, 'worker', return_value=object()):
            self.host = backend.Host(env)
        self.provider = self.host.foreground = ImageReaderFixture()
        self.addAsyncCleanup(self.host.close)

    async def ask(self):
        query = 'On page 1 of panel.png, which direction does the arrow point?'
        intent = rag_host.legacy_intent(query)
        intent.update(version=1, original=query, deadline_ms=750)
        key = {'revision': 1, 'session_id': 'fixture', 'epoch': None, 'owner_scope': 'reader'}
        frames = []
        with patch.object(backend, 'emit', side_effect=frames.append):
            await self.host.answer({'turn_key':key, 'intent':intent, 'text':query,
                                    'revision':1, 'epoch':None, 'history':[]})
        return frames

    async def test_opposite_pixels_produce_attributed_bound_model_observations(self):
        for direction in ('right', 'left'):
            panel(self.file, direction == 'right')
            build(self.root, self.cache, ocr=False)
            result = (await self.ask())[-1]
            self.assertEqual(result['presentation']['kind'], 'answer', result)
            record, = result['grounding']['records']
            self.assertEqual(record['claim_type'], 'derived')
            self.assertIn('model', record['speech']['text'].lower())
            self.assertIn(direction, record['speech']['text'])
            item, = result['items']
            self.assertEqual(item['image_sha256'], self.provider.calls[-1])
            self.assertEqual(record['support'], [{'evidence_id':item['source'], 'span_id':item['span_id']}])
        self.assertEqual(len(set(self.provider.calls)), 2)

    async def test_default_unavailable_provider_unclear_or_bad_handle_cannot_speak(self):
        self.host.env.pop('ME4_RAG_MODEL_EVIDENCE')
        self.assertEqual((await self.ask())[-1]['decision_reason'], 'visual_unavailable')
        self.assertEqual(self.provider.calls, [])
        self.host.env['ME4_RAG_MODEL_EVIDENCE'] = '1'
        for override in ({'direction':'unclear'}, {'inspection_id':'old'},
                         {'direction':'right at 61 degrees'}, {'speech':'arbitrary claim'}):
            self.provider.override = override
            self.assertEqual((await self.ask())[-1]['decision_reason'], 'visual_unavailable')
        self.provider.available = False
        self.assertEqual((await self.ask())[-1]['decision_reason'], 'visual_unavailable')

    async def test_changed_source_during_inspection_revokes_observation(self):
        self.provider.change = lambda: panel(self.file, False)
        frames = await self.ask()
        self.assertEqual(frames[-1]['decision_reason'], 'source_changed')
        self.assertFalse(any(frame['kind'] in {'segment','rag_packet'} for frame in frames))

    def test_recheck_compares_actual_rendered_page_to_inspected_image(self):
        q = 'On page 1 of panel.png, which direction does the arrow point?'
        data = rag_host.collect(rag_host.legacy_intent(q), self.host.env)
        item = data['items'][0]
        with open_collection(self.root, self.cache) as c:
            ref = item['ref']
            self.assertEqual(item['image_sha256'], hashlib.sha256(c.pixels(c.read(ref))).hexdigest())
        with self.assertRaisesRegex(ValueError, 'image'):
            rag_host.recheck(self.host.env, [item], data['scopes'], (ref, '0'*64))
        # Even a matching grant and metadata cannot replace the original
        # page pixels: release recomputes their digest from the source.
        item['image_sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'Inspected page image changed'):
            rag_host.recheck(self.host.env, [item], data['scopes'], (ref, '0'*64))


    async def test_actual_pi_adapter_sends_verified_jpeg_only_for_image_input_type(self):
        from me3.pi_foreground import PiForegroundBackend
        from test_pi_foreground_v1 import FIXTURE

        q = 'On page 1 of panel.png, which direction does the arrow point?'
        images = rag_host.collect(rag_host.legacy_intent(q), self.host.env)['images']
        with tempfile.TemporaryDirectory() as folder:
            fixture = Path(folder) / 'pi.py'
            script = FIXTURE.replace('LEVEL', '"off"').replace(
                'elif kind=="prompt": data={"disposition":"started"}',
                'elif kind=="prompt":\n  assert r["images"] == ' + repr(images)
                + '\n  data={"disposition":"started"}')
            for supported in (False, True):
                metadata = ', "input":["text","image"]' if supported else ', "input":["text"]'
                fixture.write_text(script.replace('"id":"exact"', '"id":"exact"' + metadata))
                rpc = PiForegroundBackend((sys.executable, str(fixture)), provider='fixture',
                                          model='exact', timeout=3)
                try:
                    if supported:
                        self.assertEqual([p async for p in rpc.stream('inspect', images=images)], ['Hello.'])
                    else:
                        with self.assertRaisesRegex(ValueError, 'does not accept images'):
                            _ = [p async for p in rpc.stream('inspect', images=images)]
                finally:
                    await rpc.close()
