# ME4 benchmarks on Windows, 2 December 2026

The [follow-up diagnosis using the installed Pi agent](PI_DIAGNOSIS.md) includes the matched RAG replay, voice-stage traces and controlled comparisons.

The [warm voice and ten-page retrieval rerun](WARM_RERUN.md) compares the replacement with these measurements.

The [addressee and spoken-fallback rerun](ADDRESSEE_RERUN.md) measures false
turns, direct-turn retention, playback latency and document answer reliability
against the warm configuration.

The [side-talk and SmartTurn rerun](SIDE_TALK_ENDPOINT.md) compares the same
voice course and held-out clips with the previous addressee rerun.

The [Pi latency and Roomie rerun](P95_AND_ROOMIE.md) measures the two recovered
replies, end-to-end and audible p95, and direct-turn retention on live Deepgram finals.

The checkout was on `codex/me4-modular-voice-rag` at base `2c32c17`, with local changes. Measurements used the Windows x64 host. The course runner supplied digital microphone input and recorded digital speaker output. The RAG runner submitted text. The application's existing environment file supplied credentials. Weights, credentials, and benchmark corpora are excluded from this report.

## Document retrieval and answering

The published `crb` runner at `eef79dd7a35edd1df27b7f8884e28c5a8e9754fc` completed its real-data practice plan. It issued 20 retrieval requests and 50 answer requests across the HR and computer-science ViDoRe V3 packs and CRAG Task 1. All three pack checksum checks passed. The application used its existing FTS5 search, foreground Responses adapter with `gpt-6-luna`, and Rust speech-presentation validation. Gold mode supplied the requested pages directly. CRAG used only the supplied HTML evidence and query time. Each question started with empty conversational history. [Upstream benchmark](https://github.com/airimonda/me4-rag-bench/tree/eef79dd7a35edd1df27b7f8884e28c5a8e9754fc)

The adapter indexed the supplied per-page Markdown. Of 1,110 HR pages, 1,098 had indexable text. Of 1,360 computer-science pages, 1,358 had indexable text. Gold mode could include paired images for visual questions. The Markdown end-to-end path retrieved text. These measurements do not establish image-retrieval quality.

An additional retrieval-only pass used every English ViDoRe question, with the published relevance judgments and scoring functions. ME4 returned up to four hits before deduplication. The latency column measures the in-process search, read and page-ID mapping on this host.

| Dataset | Scored queries | nDCG@10 (0–100) | Recall@10 | Median retrieval |
| --- | ---: | ---: | ---: | ---: |
| Computer science | 215 | 48.81 | 44.06% | 9.6 ms |
| HR | 318 | 33.83 | 32.93% | 11.7 ms |

The practice run's OpenRouter judge returned HTTP 401 on 38 calls. A separate rescore of the identical saved answers used OpenAI GPT-4.1 through its own endpoint, the upstream grading prompts, rule-based decisions and aggregation. All alternate judgments completed. The small sample and different judge preclude a published rank. The application returned a completed JSON answer per request. The runner's total latency was 4.14 s median and 5.49 s p90 across its 29 eligible post-warmup records. This timing includes the whole answer. API spend was unmeasured.

| Answer test | Strictly correct with supplied pages | Strictly correct end to end |
| --- | ---: | ---: |
| Computer science | 4/10 | 4/10 |
| HR | 7/10 | 4/10 |

CRAG classified 3 of 10 answers as accurate, 2 as hallucinated and 5 as missing. Its truthfulness score was +10 on the −100 to +100 scale. Seven of the 50 answer requests returned an application error. Six presentations required a visual but lacked fallback speech, and one grounded answer lacked a source reference. Those errors stayed in the saved results.

[Original practice report](../../../.local/benchmarks/me4-20261202/runs/me4-windows/20261202-001057/report.html) · [Alternate judge report](../../../.local/benchmarks/me4-20261202/rag-openai-judge/report.html) · [Full retrieval scores](../../../.local/benchmarks/me4-20261202/full-retrieval.json) · [Benchmark adapter](../../../.local/benchmarks/me4-20261202/rag_adapter.py)

## Native Beemo regression benchmark

`python beemo/benchmark.py` passed 30 Python tests and 16 executed Node tests. The command uses the native Windows test selection. Both frozen lecture questions retrieved the required page pairs. The CNN case took 711 ms and the Transformer case took 735 ms, including Python process startup. [Native run log](../../../.local/benchmarks/me4-20261202/beemo.log)

## Course voice benchmark

The unchanged course runner at `57eaddbc188ce9a19b8fd002b575f703426956f4` used the release `bmod console`, the configured Pi foreground, Deepgram, Silero, SmartTurn and the local Beemo Piper voice. Its existing loopback transport supplied and recorded PCM. Each trial reset the session. The run used seed 231, three rounds and ten stage phrases repeated three times. It completed the queue in 1,430 seconds. Of 60 scheduled items, 59 completed and one disconnected. Including the clean comparison recordings, the scorer processed 71 of 72 variants. All 71 received a final score record. The scorer used faster-whisper small, with semantic judging and UTMOS disabled.

| Course measurement | Eligible samples | Mean | p95 | Target |
| --- | ---: | ---: | ---: | ---: |
| End of user speech to reply audio | 11 | 6.09 s | 8.03 s | 4.0 s |
| Final ASR after VAD end | 29 | 1.14 s | 1.31 s | 0.8 s |
| TTS request to first generated audio | 15 | 1.39 s | 1.79 s | 0.6 s |
| Barge-in stop latency | 1 | 0.284 s | 0.284 s | 0.8 s |

Of the 30 scheduled stage phrases, 29 produced a recording. Nine yielded a usable playback mark and two additional phrases yielded audio-based latency. Eighteen recorded phrases yielded neither timing. The reported p95 applies to those eleven measurable replies. ASR word error rate was 8.9% over 29 phrases. The foreground emitted no first-token timing marks. The scorer counted 3/3 missed turn-taking trials and 0/6 false turns. Two of the three v1 interruption clips never played their cut-in because there was no initial answer. These counts limit conclusions about interruption handling.

The first launch exposed a Windows code-page mismatch in the Beemo phrase catalog. Reading the catalog explicitly as UTF-8 and rebaking one cue made all twelve cached clips readable under the native locale. The course environment also needed the installed Visual C++ runtime and the upstream stage-mark helper. The measurements above come from the subsequent run. The single disconnect in that run remains counted. The RAG run overlapped part of the voice recording on this workstation. No physical microphone, speaker or Raspberry Pi participated.

[Course report](../../../.local/fd-benchmark-20261107/runs/me4-windows/2026-12-02_00-13-05/results.html) · [Per-phrase timings](../../../.local/fd-benchmark-20261107/runs/me4-windows/2026-12-02_00-13-05/stage_latency.json) · [Course invocation](../../../.local/benchmarks/me4-20261202/course.ps1)
