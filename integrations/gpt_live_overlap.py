"""Compare trusted-room voice modes with identical synthesized overlap clips."""

from __future__ import annotations

import argparse
import asyncio
from functools import partial
import hashlib
import json
import os
from pathlib import Path
import time

from integrations.spoken_behavior_eval import digital_transport, feed, prepare

OPENING = "Explain how rain forms in four short sentences, with an example."
OVERLAPS = {
    "yeah": "Yeah.",
    "mm-hmm": "Mm-hmm.",
    "correction": "Actually, explain how snow forms instead.",
}


async def trial(root, mode, case, audio, speech, connect):
    import httpx

    from me3.audio_pipeline import build
    from me3.foreground import configured_foreground
    from me3.harnesses import configured_backend
    from me3.runtime import AgentRuntime

    rows, captures = [], {}
    start = time.monotonic_ns()

    def record(event, **fields):
        rows.append({"event": event, "mono_ns": time.monotonic_ns(), **fields})

    async def check_voice():
        if task.done() or any(r["event"] == "voice_closed" for r in rows):
            await task
            raise RuntimeError("Voice pipeline closed during trial")

    async def until(condition, seconds=20):
        async with asyncio.timeout(seconds):
            while True:
                await check_voice()
                value = condition()
                if value:
                    return value
                await asyncio.sleep(0.005)

    transport, ready = digital_transport(record, captures)
    runtime = AgentRuntime(root, configured_backend(), configured_foreground(), memory_enabled=False)
    trace = runtime.supervisor.trace

    def traced(event, **fields):
        trace(event, **fields)
        if event in {"user_started", "floor_decision", "speech_cancelled",
                     "provisional_backchannel_resumed"}:
            record(event, **fields)

    runtime.supervisor.trace = traced

    def voice(kind, **fields):
        if kind == "voice_closed":
            record(kind, **fields)

    control = task = None
    report = {"mode": mode, "case": case, "overlap_observed": False}
    try:
        run, control = await build(
            transport, root, runtime=runtime, profile="terminal-demo",
            terminal_demo_owner="synthetic-overlap", speech=speech, on_stage=record,
            on_voice=voice, live_connect=connect,
        )
        task = asyncio.create_task(run)
        await until(ready.is_set)
        await feed(transport.source, audio["opening"], "opening", record)
        opening_end = time.monotonic_ns()
        first = await until(lambda: next((r for r in rows if r["event"] == "pcm"
                                         and r["peak"] >= 128 and r["mono_ns"] >= opening_end), None))
        onset = await feed(transport.source, audio[case], case, record)
        if onset is None:
            raise RuntimeError("Test overlap clip had no audible samples")
        old = first["context"]
        audible = [r for r in rows if r["event"] == "pcm" and r["peak"] >= 128]
        report["overlap_observed"] = any(
            r["context"] == old and r["mono_ns"] <= onset
            < r["mono_ns"] + r["samples"] * 10**9 / 24000 for r in audible
        )
        if case == "correction":
            try:
                await until(lambda: any(
                    r["event"] == "pcm" and r["peak"] >= 128
                    and r["context"] != old and r["mono_ns"] >= onset for r in rows
                ))
            except TimeoutError:
                pass
        else:
            await asyncio.sleep(3)
        decision = next((r for r in rows if r["event"] in {
            "floor_decision", "provisional_backchannel_resumed",
        } and r["mono_ns"] >= onset), None)
        closed_at = next((r["mono_ns"] for r in rows if r["event"] == "voice_closed"), float("inf"))
        cutoff = next((r["mono_ns"] for r in rows if r["event"] == "speech_cancelled"
                       and onset <= r["mono_ns"] < closed_at), None)
        later_pcm = [r for r in rows if r["event"] == "pcm" and r["peak"] >= 128
                     and r["mono_ns"] >= onset]
        old_audio_end = max(
            r["mono_ns"] + r["samples"] * 10**9 / 24000 for r in audible + later_pcm
            if r["context"] == old
        )
        first_user = next((r["mono_ns"] for r in rows if r["event"] == "user_started"
                           and r["mono_ns"] >= onset), None)
        report.update(
            floor_decision=decision.get("decision", "backchannel") if decision else None,
            cut_requested_ms=round((cutoff - onset) / 1e6, 1) if cutoff else None,
            last_old_frame_end_ms=round((old_audio_end - onset) / 1e6, 1),
            old_pcm_after_cut=sum(r["context"] == old and r["mono_ns"] > cutoff
                                  for r in later_pcm) if cutoff else None,
            same_context_after_decision=any(
                r["context"] == old and r["mono_ns"] >= decision["mono_ns"] for r in later_pcm
            ) if decision else None,
            new_context_audio=any(r["context"] != old for r in later_pcm),
            vad_onset_ms=round((first_user - onset) / 1e6, 1) if first_user else None,
            committed_text=[r["text"] for r in rows if r["event"] == "asr_final"
                            and r["mono_ns"] >= onset],
            live_generated_text="".join(
                r["text"] for r in rows
                if r["event"] == "live_output_transcript" and r["mono_ns"] >= onset
            ),
        )
        await check_voice()
    except (BufferError, OSError, RuntimeError, ValueError, httpx.HTTPError) as exc:
        report["error"] = type(exc).__name__
        if isinstance(exc, httpx.HTTPStatusError):
            report["speech_status"] = exc.response.status_code
        elif str(exc).startswith(("GPT-Live ", "ASR returned no valid transcript")):
            report["error_detail"] = str(exc)
    finally:
        if task:
            if not task.done():
                await control()
            await asyncio.gather(task, return_exceptions=True)
        await runtime.close()
    report["wall_seconds"] = round((time.monotonic_ns() - start) / 1e9, 2)
    return report


async def compare(output, modes, cases):
    from me3.audio_pipeline import ConfiguredSpeech
    from me3.duplex_voice import settings
    from me3.gpt_live import LiveSession

    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if "live" in modes and not key:
        raise ValueError("Set OPENAI_API_KEY to compare against GPT-Live.")
    config = settings()
    speech = ConfiguredSpeech(config)
    results = []
    try:
        await speech.start()
        stimuli = {"opening": OPENING, **{case: OVERLAPS[case] for case in cases}}
        audio = await prepare(speech, output, stimuli, keep_audio=False)
        hashes = {name: hashlib.sha256(pcm).hexdigest() for name, pcm in audio.items()}
        for mode in modes:
            connect = partial(LiveSession.connect, key) if mode == "live" else None
            for case in cases:
                result = await trial(output / mode / case, mode, case, audio, speech, connect)
                if not result["overlap_observed"] and (
                    result.get("speech_status") == 503
                    or result.get("error_detail") == "GPT-Live connection failed (TimeoutError)."
                ):
                    # Let an interrupted inference request finish before retrying.
                    await asyncio.sleep(2)
                    previous = result
                    result = await trial(
                        output / mode / (case + "-retry"), mode, case, audio, speech, connect,
                    )
                    result["initial_attempt"] = previous
                results.append(result)
        return {"evidence": "paced synthetic PCM, local digital sink", "input_sha256": hashes,
                "asr_model": config["asr_model"], "tts_model": config["tts_model"], "trials": results}
    finally:
        await speech.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backend", choices=("both", "chained", "live"), default="both")
    parser.add_argument("--case", choices=OVERLAPS, help="Run only the selected overlap")
    args = parser.parse_args()
    modes = ("chained", "live") if args.backend == "both" else (args.backend,)
    if "live" in modes and not os.environ.get("OPENAI_API_KEY", "").strip():
        parser.error("Set OPENAI_API_KEY to compare against GPT-Live.")
    args.output.mkdir(parents=True, exist_ok=False)
    cases = (args.case,) if args.case else tuple(OVERLAPS)
    report = asyncio.run(compare(args.output, modes, cases))
    serialized = json.dumps(report, indent=2)
    (args.output / "report.json").write_text(serialized + "\n")
    print(serialized)
    return int(any("error" in row or not row["overlap_observed"] for row in report["trials"]))


if __name__ == "__main__":
    raise SystemExit(main())
