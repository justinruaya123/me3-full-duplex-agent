import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch

from integrations.me4 import backend
from me3.file_collection import build


class GroundedHostTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / "notes"
        self.source.mkdir()
        self.file = self.source / "textbook.md"
        self.file.write_text("The amber solenoid measures −42 mV only below 9 °C.")
        self.cache = Path(tmp.name) / "cache"
        build(self.source, self.cache, ocr=False)
        with patch.object(backend, "worker", return_value=object()):
            self.host = backend.Host({"ME3_LECTURE_SOURCE": str(self.source),
                                      "ME3_LECTURE_CACHE": str(self.cache)})
        self.host.foreground = AsyncMock()
        self.addAsyncCleanup(self.host.close)

    async def ask(self, query, **options):
        intent = dict(version=1, original=query, resolved_query=query, must_ground=True,
                      scope_hints=[], required_roles=[], anchors=[], visual=False,
                      reason=None, deadline_ms=250)
        epoch = options.pop("epoch", None)
        intent.update(options)
        event = {"revision":1, "epoch":epoch, "text":query, "history":[],
                 "turn_key":{"session_id":"fixture", "revision":1,
                             "epoch":epoch,"owner_scope":"only-mine"}, "intent":intent}
        frames = []
        with patch.object(backend, "emit", side_effect=frames.append):
            await self.host.answer(event)
        return frames

    async def test_missing_evidence_does_not_call_model(self):
        frames = await self.ask("According to my textbook, what is flumoxadium?")
        self.assertEqual(frames[-1]["presentation"]["kind"], "clarification")
        self.assertEqual(frames[-1]["decision_reason"], "no_match")
        self.host.foreground.stream.assert_not_called()

    async def test_grounded_answer_has_host_packet_and_reversible_span(self):
        frames = await self.ask("What voltage does the amber solenoid measure?")
        packet = next(row["packet"] for row in frames if row["kind"] == "rag_packet")
        result = frames[-1]
        self.assertEqual(result["grounding"]["packet_id"], packet["packet_id"])
        self.assertEqual(result["grounding"]["records"][0]["speech"], result["presentation"]["speech"][0])
        self.assertIn("−42 mV only below 9 °C", result["presentation"]["speech"][0]["text"])
        self.host.foreground.stream.assert_not_called()

    async def test_local_speech_releases_verified_first_record_before_terminal(self):
        frames = await self.ask("According to the textbook, explain the amber solenoid.", epoch=3)
        self.assertEqual([frame["kind"] for frame in frames], ["rag_packet", "segment", "result"])
        early, terminal = frames[1:]
        self.assertEqual(early["grounding"]["packet_id"], terminal["grounding"]["packet_id"])
        self.assertEqual(early["segment"], terminal["presentation"]["speech"][0])

    async def test_named_document_cannot_be_substituted(self):
        (self.source / "lens.md").write_text("The lens center is red.")
        build(self.source, self.cache, ocr=False)
        for query in ("According to missing.pdf, what does the amber solenoid measure?",
                      "According to lens.md, what does the amber solenoid measure?"):
            frames = await self.ask(query)
            self.assertEqual(frames[-1]["presentation"]["kind"], "clarification")
            self.assertEqual(frames[-1]["items"], [])

    async def test_explicit_csv_in_root_precedes_configured_course_default(self):
        from integrations.me4.rag_host import collect, legacy_intent
        query = "Read the amber pressure in calibration.csv."
        self.assertTrue(legacy_intent(query)["must_ground"])
        default = self.source / "versions/2026/theory"
        default.mkdir(parents=True)
        (default / "other.md").write_text("The amber pressure is 178 kPa.")
        (self.source / "calibration.csv").write_text("The amber pressure is 42 kPa.")
        build(self.source, self.cache, ocr=False)
        env = {**self.host.env, "ME4_FILES_DIR":str(self.source), "ME4_FILES_MODEL_DIR":"fixture"}
        data = collect(legacy_intent(query), env, model_factory=lambda _: None)
        self.assertEqual([item["file"] for item in data["items"]], ["calibration.csv"])
        self.assertIn("42 kPa", data["items"][0]["text"])

    async def test_provider_stream_revalidates_after_first_record_and_source_edit(self):
        self.host.env["ME4_RAG_MODEL_EVIDENCE"] = "1"
        query = "According to my textbook, what does the amber solenoid measure?"
        class Stream:
            async def stream(_, prompt, *, images):
                from integrations.me4.rag_draft import extractive
                request = json.loads(prompt)
                draft = extractive(request["evidence"])
                draft["records"][0]["speech"]["text"] = "The amber solenoid measures −42 mV only below 9 °C."
                wire = json.dumps(draft)
                split = wire.index('], "visuals"') + 1
                yield wire[:split]
                self.file.write_text("Replacement, no approved value.")
                yield wire[split:]
        self.host.foreground = Stream()
        frames = await self.ask(query, epoch=3)
        self.assertEqual([f["kind"] for f in frames], ["rag_packet", "segment", "result"])
        self.assertEqual(frames[-1]["decision_reason"], "source_changed")
        self.assertFalse(frames[-1]["items"])

    async def test_one_read_more_opens_additional_evidence_with_same_budget(self):
        self.host.env["ME4_RAG_MODEL_EVIDENCE"] = "1"
        self.file.write_text("\n".join(
            ("Amber solenoid calibration is measured here. " if i == 0 else f"Section detail {i} concerns a coil. ") * 16
            for i in range(9)))
        build(self.source, self.cache, ocr=False)
        from integrations.me4.rag_draft import extractive
        for twice in (False, True):
            attempts = []
            async def generate(request, images, schema, instruction, **kwargs):
                item = request["evidence"][0]
                attempts.append(item["span_id"])
                if twice or len(attempts) == 1:
                    return {"decision":{"action":"read_more", "reason":"missing_role",
                                        "missing_roles":[], "anchor_id":item["span_id"]},
                            "records":[], "visuals":[]}
                return extractive(request["evidence"])
            self.host._generate_json = generate
            frames = await self.ask("According to the textbook, explain the amber solenoid calibration.")
            self.assertEqual(len(set(attempts)), 2)
            self.assertEqual(frames[-1]["presentation"]["kind"], "clarification" if twice else "answer")

    async def test_read_more_can_name_an_existing_role_without_a_model_minted_anchor(self):
        self.host.env["ME4_RAG_MODEL_EVIDENCE"] = "1"
        self.file.write_text("\n".join(
            ("Amber solenoid winding. " if i == 0 else f"Detail {i} about a winding. ") * 30
            for i in range(10)))
        build(self.source, self.cache, ocr=False)
        from integrations.me4.rag_draft import extractive
        pages = []
        async def draft(request, *args, **kwargs):
            pages.append(request["evidence"][0]["span_id"])
            if len(pages) == 1:
                return {"decision":{"action":"read_more", "reason":"missing_role",
                                    "missing_roles":["reference"], "anchor_id":None},
                        "records":[], "visuals":[]}
            return extractive(request["evidence"])
        self.host._generate_json = draft
        frames = await self.ask("Explain the textbook amber solenoid winding.", required_roles=["reference"])
        self.assertEqual(len(set(pages)), 2)
        self.assertEqual(frames[-1]["presentation"]["kind"], "answer")

    async def test_research_decision_proposes_locally_without_starting_a_job(self):
        self.host.env["ME4_RAG_MODEL_EVIDENCE"] = "1"
        self.host._generate_json = AsyncMock(return_value={"decision":{
            "action":"research", "reason":"missing_role", "missing_roles":[], "anchor_id":None},
            "records":[], "visuals":[]})
        with patch.object(self.host, "open_jobs") as jobs:
            frames = await self.ask("Explain the textbook amber solenoid.")
        jobs.assert_not_called()
        self.assertIn("/task", frames[-1]["presentation"]["speech"][0]["text"])
        self.assertEqual(frames[-1]["presentation"]["kind"], "clarification")

    async def test_mixed_request_looks_up_only_user_supplied_public_half(self):
        reply = backend.simple_speech("Public result.", visuals=[{"title":"Public source"}])
        self.host.lookup = AsyncMock(return_value=reply)
        public = "Search the web for the Eiffel Tower height."
        local = "According to my textbook what does the amber solenoid measure?"
        frames = []
        with patch.object(backend, "emit", side_effect=frames.append):
            await self.host.answer({"revision": 3, "epoch":None, "history":[],
                                    "text": local + " Also " + public, "local":local, "public_query":public})
        self.host.lookup.assert_awaited_once_with(public)
        self.assertIn({"title":"Public source"}, frames[-1]["presentation"]["visuals"])
        self.assertTrue(frames[-1]["items"])

    async def test_unavailable_scope_and_undelivered_anchor_never_search_global(self):
        for opts, reason in [({"scope_hints":["versions/2023"]}, "scope_unavailable"),
                             ({"reason":"undelivered_focus"}, "undelivered_focus")]:
            frames = await self.ask("What about that amber solenoid?", **opts)
            self.assertEqual(frames[-1]["decision_reason"], reason)
            self.assertFalse(frames[-1]["items"])

class GroundedDraftTests(unittest.TestCase):
    def test_support_policy_rejects_invented_number_or_reversed_condition(self):
        from integrations.me4.rag_draft import validate_claim
        item = {"source": "S1", "span_id":"a", "text": "The offset must not exceed −42 mV."}
        for text in ("The offset must exceed −42 mV.", "The offset must not exceed 42 mV."):
            record = {"speech":{"text":text,"text_without_visual":None, "evidence_ids":["S1"]},
                      "support":[{"evidence_id":"S1","span_id":"a"}],"claim_type":"source_claim"}
            with self.assertRaises(ValueError):
                validate_claim(record, [item])

    def test_matching_citation_does_not_authorize_swapped_units_or_conditions(self):
        from integrations.me4.rag_draft import validate_claim
        for source, proposal in [("The pressure is 42 kPa.", "The pressure is 42 kg."),
                                 ("Do not heat above 12 K.", "Do not heat below 12 K."),
                                 ("The flag is blue.", "The flag is gold.")]:
            item = {"source":"S1", "span_id":"a", "text":source}
            record = {"speech":{"text":proposal, "evidence_ids":["S1"]}, "claim_type":"source_claim",
                      "support":[{"evidence_id":"S1","span_id":"a"}]}
            with self.subTest(proposal=proposal), self.assertRaises(ValueError):
                validate_claim(record, [item])

    def test_stream_parser_requires_decision_and_complete_record(self):
        from integrations.me4.rag_draft import first_record
        record = {"speech":{"text":"Quoted braces } inside speech."}}
        start = '{"decision":{"action":"answer","reason":"sufficient","missing_roles":[],"anchor_id":null},"records":['
        wire = start + json.dumps(record)
        self.assertIsNone(first_record(wire[:-1]))
        self.assertEqual(first_record(wire), record)
        self.assertIsNone(first_record(wire.replace('"answer"', '"read_more"')))

class SpokenExcerptTests(unittest.TestCase):
    def test_table_headers_units_and_signs_survive_spoken_conversion(self):
        from integrations.me4.rag_draft import extractive
        row = {"source":"S1", "span_id":"a", "text":"Mode | Offset (mV)\nIdle | −42\nOnly below 9 °C."}
        text = extractive([row])["records"][0]["speech"]["text"]
        self.assertNotIn("|", text)
        for token in ("Mode", "Offset (mV)", "Idle", "−42", "Only below 9 °C"):
            self.assertIn(token, text)

class ScopePlanTests(unittest.TestCase):
    def test_comparison_subject_after_both_material_names_applies_to_each_search(self):
        from integrations.me4.rag_host import resolve_scopes
        from me3.file_collection import open_collection
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "files"
            for role in ("slides", "reference"):
                folder = source / "courses" / "cs138" / role
                folder.mkdir(parents=True)
                (folder / "fixture.md").write_text("Solstice-X9 has a threshold of 3 metres.")
            cache = Path(tmp) / "cache"
            build(source, cache, ocr=False)
            with open_collection(source, cache) as c:
                plans = resolve_scopes(c, "Compare the CS 138 slides and reference book limits for Solstice-X9.",
                                       ["courses/cs138"], True)
                self.assertEqual({p for _, p in plans}, {"courses/cs138/slides", "courses/cs138/reference"})
                self.assertTrue(all("Solstice-X9" in query for query, _ in plans))

    def test_delivered_root_scope_precedes_collection_default(self):
        from integrations.me4.rag_host import resolve_scopes
        from me3.file_collection import open_collection
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "files"
            notes = source / "versions/2026/theory"
            notes.mkdir(parents=True)
            (notes / "a.md").write_text("Other lecture.")
            (source / "selected.md").write_text("Previously selected slide.")
            cache = Path(tmp) / "cache"
            build(source, cache, ocr=False)
            with open_collection(source, cache) as c:
                self.assertEqual(resolve_scopes(c, "Explain that lecture.", ["."], True),
                                 [("Explain that lecture.", None)])
