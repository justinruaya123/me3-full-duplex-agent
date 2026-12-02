import json
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

from integrations.me4 import backend


class ConsoleLifecycleTests(unittest.TestCase):
    def test_cascaded_capture_waits_for_foreground_ready(self):
        import time

        root = Path(__file__).resolve().parents[1]
        binary = root / ".local/bmod-target/release/bmod.exe"
        if not binary.is_file():
            self.skipTest("installed Windows Beemo release required")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "sitecustomize.py").write_text(
                "import json, os, sys, time\nfrom pathlib import Path\n"
                "p = Path(os.environ['BEEMO_TEST_DIR'])\n"
                "if sys.orig_argv[-1:] == ['integrations.me4.backend']:\n"
                "    (p/'booting').touch()\n"
                "    while not (p/'release').exists(): time.sleep(.02)\n"
                "    print(json.dumps({'kind':'ready','harness':'pi'}), flush=True)\n"
                "    for line in sys.stdin:\n"
                "        if json.loads(line).get('op') == 'close': break\n"
                "    os._exit(0)\n"
                "if 'me3.parakeet_voice' in sys.orig_argv:\n"
                "    (p/'microphone').touch()\n"
                "    for line in sys.stdin:\n"
                "        if json.loads(line).get('op') == 'close': break\n"
                "    os._exit(0)\n", encoding="utf8")
            def wait_file(name, timeout):
                deadline = time.monotonic() + timeout
                while time.monotonic() < deadline and not (folder / name).exists():
                    time.sleep(.02)
                return (folder / name).exists()
            env = {**os.environ, "PYTHONPATH": tmp, "BEEMO_TEST_DIR": tmp,
                   "ME4_FRONTEND":"cascaded", "ME3_PYTHON":sys.executable}
            with subprocess.Popen([binary, "console"], cwd=root, env=env, stdin=subprocess.PIPE,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
                try:
                    proc.stdin.write(b"/me3 duplex\n")
                    proc.stdin.flush()
                    self.assertTrue(wait_file("booting", 8))
                    self.assertFalse(wait_file("microphone", 1))
                    (folder / "release").touch()
                    self.assertTrue(wait_file("microphone", 8))
                finally:
                    (folder / "release").touch()
                    proc.stdin.write(b"/quit\n")
                    proc.stdin.close()
                    proc.wait(timeout=8)

    def test_quit_exits_even_if_terminal_input_stays_open(self):
        root = Path(__file__).resolve().parents[1]
        binary = root / ".local/bmod-target/release/bmod.exe"
        if not binary.is_file():
            self.skipTest("installed Windows Beemo release required")
        with subprocess.Popen([binary, "console"], cwd=root, stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
            try:
                self.assertIn(b"Beemo", proc.stdout.readline())
                proc.stdin.write(b"/quit\n")
                proc.stdin.flush()
                self.assertEqual(proc.wait(timeout=8), 0)
            finally:
                proc.stdin.close()
                proc.wait(timeout=8)


class AdapterTests(unittest.IsolatedAsyncioTestCase):
    async def test_audio_only_pi_releases_completed_spoken_string_before_detail(self):
        first = "Start with a single steady beat."
        detail = "Practice slowly until the rhythm feels even."
        class Foreground:
            async def stream(self, prompt, *, images):
                self_test.assertNotIn("after_visual_id", prompt)
                yield '{"say":"Start with a single'
                emitted.assert_not_called()
                yield ' steady beat.",'
                self_test.assertEqual(emitted.call_args.args[0]["segment"]["text"], first)
                yield json.dumps({"detail": detail})[1:]
        self_test = self
        with (patch.object(backend, "worker"), patch.object(backend, "emit") as emitted,
              patch.object(backend, "evidence", return_value=([], []))):
            host = backend.Host({"ME3_FOREGROUND_PROFILE": "pi-fast"})
            host.foreground = Foreground()
            await host.answer({"revision": 7, "epoch": 3, "text":"How can I develop my rhythm?", "history":[]})
            output = [c.args[0] for c in emitted.call_args_list]
            self.assertEqual([e["kind"] for e in output], ["segment", "result"])
            self.assertEqual(output[0]["segment"], output[1]["presentation"]["speech"][0])
            self.assertEqual(output[1]["presentation"]["speech"][1]["text"], detail)

    async def test_committed_lecture_build_submits_website_before_qa(self):
        with (patch.object(backend, "worker"), patch.object(backend, "emit") as emitted,
              patch.object(backend, "evidence", side_effect=AssertionError("ordinary QA"))):
            host = backend.Host({"ME3_LECTURE_SOURCE": "lectures"})
            host.site_request = AsyncMock(return_value={"id": "a" * 32, "status": "queued"})
            await host.answer({"text": "Create an interactive 3D visualization using the lecture slides.",
                               "revision": 1, "history": [], "oneshot": True, "lecture_site": True})
            self.assertEqual(host.site_request.await_count, 1)
            self.assertEqual(host.site_request.await_args.args[0]["op"], "submit")
            self.assertEqual(emitted.call_args.args[0]["kind"], "result")
            host.env["ME3_CONFIRM_LOCAL_SITE"] = "1"
            await host.answer({"text": "Build an interactive viewer from the lecture slides.",
                               "revision": 2, "history": [], "oneshot": True, "lecture_site": True})
            self.assertEqual(host.site_request.await_count, 1)
            self.assertEqual(emitted.call_args.args[0]["kind"], "failure")

    async def test_personal_voice_turn_uses_pi_speech_without_incidental_lecture_evidence(self):
        spoken = "That sounds like a good place to pause."
        with (patch.object(backend, "worker"), patch.object(backend, "emit") as emit,
              patch.object(backend.RetrievalExecutor, "run", new_callable=AsyncMock) as evidence):
            evidence.return_value = backend.rag_host.empty("no_match")
            host = backend.Host({"ME3_LECTURE_SOURCE":"fixture", "ME3_LECTURE_CACHE":"unused"})
            host._generate_json = AsyncMock(return_value={"reply": spoken})
            for text in ("I suppose our break is over.", "Oh, most of my relatives live overseas.",
                         "You know, most of my relatives live overseas."):
                await host.answer({"revision": 4, "epoch": 2, "text": text, "history": []})
                evidence.assert_not_called()
                result = emit.call_args.args[0]
                self.assertEqual(result["presentation"], backend.simple_speech(spoken))
            host._generate_json.return_value = {"reply": " "}
            await host.answer({"revision": 5, "epoch": 3, "text": "I think we are done.", "history": []})
            self.assertEqual(emit.call_args.args[0]["kind"], "failure")
            host.generate = AsyncMock(return_value=backend.simple_speech("Explain the filter."))
            for text in ("I'm confused about the convolution layer.", "Tell me about pooling.",
                         "I think the lecture is about pooling.", "/files my lecture notes",
                         "My textbook calls it pooling. Why?", "Can you check my understanding?"):
                evidence.reset_mock()
                await host.answer({"revision": 6, "epoch": 4, "text": text, "history": []})
                self.assertEqual(sum(c.args[2] is backend.rag_host.collect for c in evidence.call_args_list), 1)

    async def test_visual_fallback_restores_only_the_missing_spoken_field(self):
        presentation = backend.simple_speech("First.")
        visual = {"id":"chart","kind":"markdown","title":"Volume","markdown":"Units doubled",
                  "source_ref":None,"artifact_ref":None,"columns":[],"rows":[],"evidence_ids":["S1"]}
        dependent = {"text":"The chart shows the change.", "evidence_ids":["S1"],
                     "after_visual_id":"chart", "text_without_visual":None}
        presentation["visuals"].append(visual)
        presentation["speech"].append(dependent)
        prompts = []

        class Foreground:
            async def stream(self, prompt, *, images):
                prompts.append(json.loads(prompt))
                yield json.dumps(presentation if len(prompts) == 1 else {"fallbacks":["Units doubled."]})

        with patch.object(backend, "worker"):
            host = backend.Host({})
            host.foreground = Foreground()
            seen = []
            result = await host.generate({"question":"How did volume change?", "history":[],
                                          "evidence":[{"source":"S1","text":"Units doubled."}]},
                                         [], on_segment=seen.append)
            self.assertEqual(seen, [])  # First segment has no source grant for this grounded turn.
            self.assertEqual(len(prompts), 2)
            self.assertEqual(result["speech"][0], presentation["speech"][0])
            self.assertEqual(result["speech"][1], {**dependent,"text_without_visual":"Units doubled."})
            self.assertEqual(result["visuals"], [visual])

    async def test_failed_fallback_is_bounded_and_cannot_release_dependent_speech(self):
        p = backend.simple_speech("Look at the result.", visuals=[{"id": "chart"}])
        p["speech"][0]["after_visual_id"] = "chart"

        class Foreground:
            calls = 0
            async def stream(self, prompt, *, images):
                self.calls += 1
                yield json.dumps(p if self.calls == 1 else {"fallbacks": []})

        with patch.object(backend, "worker"):
            host = backend.Host({})
            host.foreground = Foreground()
            released = []
            with self.assertRaisesRegex(ValueError, "Incomplete accessible speech"):
                await host.generate({"question": "What happened?", "evidence": []}, [],
                                    on_segment=released.append)
            self.assertEqual(host.foreground.calls, 2)
            self.assertEqual(released, [])

    async def test_selected_pi_is_warm_when_host_announces_ready(self):
        for frontend, profile, should_warm in [
            ("cascaded", "pi-fast", True), ("cascaded", "pi-chat", True),
            ("live", "pi-chat", False), ("cascaded", "responses", False),
        ]:
            with self.subTest(frontend=frontend, profile=profile):
                pi = Mock(prewarm=AsyncMock(), close=AsyncMock())
                def ready(record):
                    self.assertEqual(record["kind"], "ready")
                    self.assertEqual(pi.prewarm.await_count, int(should_warm))
                with (patch.object(backend, "configured_foreground", return_value=pi) as factory,
                      patch.object(backend, "worker", return_value=object()),
                      patch.object(backend.sys, "stdin", Mock(buffer=io.BytesIO(b'{"op":"close"}\n'))),
                      patch.object(backend, "emit", side_effect=ready)):
                    await backend.serve({"ME4_FRONTEND": frontend, "ME3_FOREGROUND_PROFILE": profile})
                    self.assertEqual(factory.call_count, int(should_warm))
                    self.assertEqual(pi.close.await_count, int(should_warm))

    async def test_digital_foreground_exports_only_stage_metadata(self):
        marks = Mock()
        with (patch.object(backend, "worker", return_value=object()),
              patch.dict(sys.modules, fdbench_marks=marks),
              patch.object(backend, "configured_foreground") as factory):
            host = backend.Host({"ME3_FDBENCH_URL": "ws://127.0.0.1"})
            self.assertIs(host.get_foreground(), host.get_foreground())
            callback = factory.call_args.kwargs["on_stage"]
            callback("llm_request", chars=20, messages=1, text="private")
            callback("llm_accepted")
            callback("llm_first_token")
            self.assertEqual([c.args[0] for c in marks.mark.call_args_list],
                             ["llm_request", "llm_first_token"])
            self.assertEqual(marks.mark.call_args_list[0].kwargs, {"chars": 20, "messages": 1})

    def test_deepgram_profile_requires_its_credential_during_preflight(self):
        settings = {"ME3_ASR_BACKEND": "deepgram", "ME3_FOREGROUND_PROFILE": "responses",
                    "ME3_FOREGROUND_MODEL": "model", "OPENAI_API_KEY": "test"}
        with patch.object(backend, "worker"), self.assertRaisesRegex(ValueError, "DEEPGRAM_API_KEY"):
            backend.doctor(settings)

    async def test_one_shot_cannot_start_a_background_job(self):
        with patch.object(backend, "worker"), patch.object(backend.Host, "open_jobs") as open_jobs:
            host = backend.Host({})
            with patch.object(backend, "emit") as emitted:
                await host.answer({"revision": 1, "text": "Delegate a task: write hello", "oneshot": True})
            open_jobs.assert_not_called()
            self.assertIn("console", emitted.call_args.args[0]["message"])

    async def test_voice_releases_complete_first_record_before_terminal(self):
        first = backend.simple_speech("Early reply.")
        wire = json.dumps(first)
        split = wire.index("], \"visuals\"")
        class Foreground:
            async def stream(self, prompt, *, images):
                yield wire[:split - 1]
                emitted.assert_not_called()
                yield wire[split - 1:split + 1]
                self_test.assertEqual(emitted.call_args.args[0]["kind"], "segment")
                yield wire[split + 1:]
        self_test = self
        with patch.object(backend, "worker"), patch.object(backend, "emit") as emitted:
            host = backend.Host({})
            host.foreground = Foreground()
            await host.answer({"revision": 7, "epoch": 2, "text": "hello", "history": []})
            self.assertEqual([c.args[0]["kind"] for c in emitted.call_args_list], ["segment", "result"])

    def test_missing_hermes_does_not_select_pi(self):
        with self.assertRaisesRegex(ValueError, "ME3_HERMES_ROOT"):
            backend.worker({"ME3_HARNESS": "hermes"})

    def test_unknown_harness_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "pi or hermes"):
            backend.worker({"ME3_HARNESS": "other"})

    async def test_hermes_receives_only_its_selected_inference_secret(self):
        from me3.harnesses import hermes_backend
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "run_agent.py").touch()
            settings = dict(ME3_HERMES_PYTHON=sys.executable, ME3_HERMES_ROOT=temp,
                            ME3_MODEL="selected", ME3_MODEL_API_KEY="selected-key")
            with patch.dict(os.environ, {"DEEPGRAM_API_KEY": "unrelated"}):
                adapter = hermes_backend(settings)
                adapter.command = (sys.executable, "-c",
                                   "import json,os,sys; json.load(sys.stdin); "
                                   "print(json.dumps({'text':str('DEEPGRAM_API_KEY' in os.environ)"
                                   "+' '+os.environ['ME3_MODEL_API_KEY']}))")
                self.assertEqual(await adapter.run("test", root), "False selected-key")

    def test_pi_javascript_entry_uses_configured_node(self):
        with tempfile.TemporaryDirectory() as temp:
            cli = Path(temp) / "cli.js"
            cli.touch()
            env = dict(ME3_HARNESS="pi", ME3_NODE=sys.executable, ME3_PI_BIN=str(cli),
                       ME3_WORKER_PROVIDER="example", ME3_WORKER_MODEL="model")
            args = backend.worker(env).command
            self.assertEqual(args[:2], (sys.executable, str(cli.resolve())))
            self.assertIn("--no-tools", args)

    def test_fixture_matches_real_gold_prompts(self):
        root = Path(__file__).resolve().parents[1]
        fixture = json.loads((root / "crates/bmod/tests/fixtures/legacy_regressions.json").read_bytes())
        actual = json.loads((root / "LE3/evaluation/questions.json").read_bytes())
        self.assertEqual({q["id"]:q["question"] for q in fixture["questions"]},
                         {q["id"]:q["question"] for q in actual})
