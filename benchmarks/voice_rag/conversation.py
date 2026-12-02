"""Replay the frozen synthetic conversations through a real stdio Rust session."""
import argparse
import asyncio
from contextlib import contextmanager
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

if __package__:
    from .run import HERE, fixture, metadata
else:
    from run import HERE, fixture, metadata


@contextmanager
def controller(binary):
    with subprocess.Popen([binary, "--stdio"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True, encoding="utf-8") as proc:
        def send(event):
            proc.stdin.write(json.dumps(event) + "\n")
            proc.stdin.flush()
            return json.loads(proc.stdout.readline())
        try:
            yield send
        finally:
            proc.stdin.close()


def score_support(gold, items, speech):
    """Count exact gold clauses attributed to the matching served source."""
    return sum(any(
        item["file"] == path and span in item["text"] and
        any(item["source"] in record["evidence_ids"] and span in record["text"]
            for record in speech)
        for item in items
    ) for path, span in gold.items())


async def evaluate(args):
    sys.path.insert(0, str(args.checkout.resolve()))
    from integrations.me4 import backend
    from me3.file_collection import build
    from me3.local_file_embeddings import local_embedder

    class BlockProvider:
        def __call__(self, *_, **__):
            raise AssertionError("External provider access forbidden in qualification")

    async def baseline_excerpt(request, images, **_):
        rows = request["evidence"]
        if not rows:
            return backend.simple_speech("No source excerpt available.", kind="clarification")
        speech = []
        for e in rows:
            # Fixed terminal generator for baseline: turns the supplied text into plain speech.
            seg = backend.simple_speech(" ".join(e["text"].replace("|", ",").split()))["speech"][0]
            seg["evidence_ids"] = [e["source"]]
            speech.append(seg)
        return {"kind":"answer", "speech":speech, "visuals":[], "terminal":True}

    results = []
    with tempfile.TemporaryDirectory() as d, controller(args.bmod) as send:
        root = Path(d) / "files"
        cache = Path(d) / "index"
        sequences = fixture(root)
        # Probe the interrupted 2025 answer immediately, before any intervening query.
        turns = [sequences[start + j] for start in range(0, len(sequences), 8)
                 for j in (0, 1, 2, 3, 4, 6, 5, 7)]
        model = local_embedder(args.model.resolve())
        build(root, cache, ocr=False, embedder=model)
        env = {"ME3_LECTURE_SOURCE":str(root), "ME3_LECTURE_CACHE":str(cache),
               "ME4_FILES_MODEL_DIR":str(args.model.resolve()), "ME4_FILES_DIR":str(root)}
        with patch.object(backend, "worker", return_value=object()):
            host = backend.Host(env)
        host.get_foreground = BlockProvider()
        host.generate = baseline_excerpt
        try:
            if args.trace_output:
                host.trace_sink = io.StringIO()
            if hasattr(host, "rag"):
                await host.rag.start()
            for case, kind, question, gold in turns:
                if kind == "direct":
                    send({"kind":"reset"})
                    versioned = send({"kind":"rag_session","version":1, "session_id":case,
                                      "owner_scope":"synthetic-owner"})["op"] == "rag_ready"
                event = send({"kind":"typed", "text":question})
                frames = []
                t0 = time.monotonic_ns()
                with patch.object(backend, "emit", side_effect=frames.append):
                    await host.answer(event)
                terminal = frames[-1]
                with_receipt = False
                result = None
                for frame in frames:
                    if frame["kind"] in {"rag_packet", "result"}:
                        result = send(frame)
                        if result["op"] == "error":
                            break
                ms = (time.monotonic_ns() - t0) * 1e-6
                delivered = result is not None and result["op"] == "present"
                if delivered:
                    dmeta = result.get("delivery")
                    if dmeta:
                        for segment in dmeta["segment_ids"]:
                            status = "interrupted" if kind == "version" else "completed"
                            send({"kind":"rag_delivery", **{k:v for k,v in dmeta.items() if k != "segment_ids"},
                                  "segment_id":segment, "status":status, "modality":"console"})
                            with_receipt = True
                    elif not versioned and kind != "version":
                        send({"kind":"played", "revision":event["revision"]})
                answer = terminal.get("presentation", {}).get("kind")
                speech = terminal.get("presentation", {}).get("speech", []) if delivered else []
                items = terminal.get("items", [])
                covered = sum(any(item["file"] == p and span in item["text"] for item in items)
                              for p, span in gold.items())
                attributed = score_support(gold, items, speech)
                results.append({"id":case, "type":kind, "presented":delivered, "kind":answer,
                    "reason":terminal.get("decision_reason"), "error":result.get("message") if result else terminal["kind"],
                    "fixture_receipt":with_receipt, "attributed":attributed, "gold_roles":len(gold), "covered":covered,
                    "supported_answer":bool(gold) and delivered and answer == "answer" and covered == len(gold)
                                       and attributed == len(gold),
                    "correct_abstention":not gold and delivered and answer == "clarification",
                    "ms":round(ms,3)})
        finally:
            await host.close()
        if args.trace_output:
            args.trace_output.write_text(host.trace_sink.getvalue(), encoding="utf-8")
    report = metadata(args.checkout, args.model)
    report["manifest_sha256"] = hashlib.sha256((HERE / "manifest.json").read_bytes()).hexdigest()
    args.output.write_text(json.dumps({**report, "mode":"Rust stdio + local host, deterministic extractive speech; simulated receipts",
                                       "rows":results}, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--bmod", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--trace-output", type=Path, help="Optional payload-free candidate stage trace in JSONL")
    asyncio.run(evaluate(parser.parse_args()))
