# Pi reply latency and the “Roomie” side conversation

The comparator is the [preceding Windows voice run](SIDE_TALK_ENDPOINT.md). Both runs used the current Pi foreground, streaming Deepgram Nova-3, Silero, SmartTurn and the same Beemo Piper voice. The course used direct digital audio, seed 231, three repetitions of ten phrases, and three duplex rounds. Faster-whisper small transcribed recorded output for scoring.

## Matched voice course

| Measure | Previous | Current |
|---|---:|---:|
| Scheduled items completed / recording variants scored | 60/60 · 72/72 | 60/60 · 72/72 |
| Latency phrases with transcribed answer audio | 28/30 | 30/30 |
| Official end-to-end mean / p95 | 4.150 / 4.593 s | 2.839 / 3.165 s |
| Recorded audible onset mean / p95 | 4.438 / 4.782 s | 3.135 / 3.777 s |
| ASR final p95 | 1.208 s | 0.920 s |
| Pi first token p95 | 4.388 s | 1.935 s |
| Piper first buffer p95 | 0.376 s | 0.238 s |
| Explicit turns with a scored spoken reply | 3/3 | 3/3 |
| Standalone negatives that triggered a reply | 0/6 | 0/6 |
| Side-talk overlays that triggered another Pi request | 0/3 | 0/3 |

The official clock runs from VAD end to the first speaker callback. Recorded onset measures from the end of the input speech to audible output. All 28 phrases with substantive speech in both runs started sooner on the recording. Their median improvement was 1.296 s. The final run's slowest callback was 3.808 s and its slowest audible onset was 4.228 s. Both runs used identical queues, and captured input PCM matched for all nine explicit and standalone negative trials. [Previous scorecard](../../../.local/fd-benchmark-20261107/runs/me4-windows/2026-12-02_03-39-19/results.html) · [Current scorecard](../../../.local/fd-benchmark-20261107/runs/me4-windows/2026-12-02_04-29-57/results.html) · [Per-recording comparison](../../../.local/benchmarks/me4-20261202/voice-p95-final-20261202/paired-floor-results.json)

Guitar and retirement both had silent second repetitions previously. Their new recorded answers began at 3.076 s and 2.948 s respectively. Beemo gave beginner guitar practice advice and described an employer retirement match. All three repetitions of each prompt contained transcribed speech. Provider first-token latency varied between runs, so the timing comparison includes provider variation. A partial development run exposed a cold-start readiness race and was excluded from both scorecards. [Guitar recording](../../../.local/fd-benchmark-20261107/runs/me4-windows/2026-12-02_04-29-57/trials/r02_stage_latency_phrase_v15_interruption_188/her.flac) · [Retirement recording](../../../.local/fd-benchmark-20261107/runs/me4-windows/2026-12-02_04-29-57/trials/r02_stage_latency_phrase_v1_interrupt_73/her.flac)

Beemo resumed its answer on all three side-talk overlays, up from two. Separate background-speech overlays still triggered a second Pi request on 3/3 trials in each run. Beemo resumed within the window on two of those three in the current run and on three previously. The course used digital transport on Windows without a semantic judge or physical room capture.

## What changed on the live path

For an ordinary voice question, Pi returns a short opening answer before optional detail. Once the opening string is complete, Rust validates it and sends it to the warm Beemo worker. Detailed or grounded presentations retain their existing validation. The worker trims leading synthesis padding while preserving 40 ms before the first audible sample. A request to open the cascaded microphone waits for foreground readiness, including after a profile switch.

Deepgram can now signal a native endpoint after 300 ms on this path. A settled question can end sooner when SmartTurn also reports completion, the endpoint covers the speech tail, and the final transcript still matches. The earlier corroboration and pause rules still handle uncertain endings. [Architecture and turn ownership](../../ARCHITECTURE_REVIEW.md)

## Held-out clips

The fixed set has 113 direct turns, seven side conversations, eight background conversations and three TV/radio clips. A fresh live Deepgram replay produced a final transcript for every clip. We applied both versions of the addressee check to the same PCM and provider transcript. Eight additional synthesized prompts tested genuine direct uses of “roomy.”

| Decision on live Deepgram finals | Before | After |
|---|---:|---:|
| Direct clips accepted | 113/113 | 113/113 |
| Side conversations rejected | 6/7 | 7/7 |
| Background conversations rejected | 5/8 | 5/8 |
| TV/radio clips rejected | 2/3 | 2/3 |
| Additional direct “roomy” prompts accepted | 8/8 | 8/8 |

Only the known “Roomie” recording changed. Deepgram transcribed the first word as “roomy” with confidence 0.539. In an uninvited turn, that uncertain opening, a remark about a recurring shared condition, and the household proposal “Groceries?” together identify likely side talk. All 113 direct clips also stayed eligible at one-eighth amplitude using the reference transcript, and the gate accepted all 12 written direct challenges. The seven known side clips provide regression coverage. These recordings do not measure behavior with new speakers or a physical microphone. [Same-final gate comparison](../../../.local/benchmarks/me4-p95-holdouts/live-gate.json) · [Reference and PCM](../../../.local/benchmarks/me4-p95-holdouts/holdout.json) · [Reduced gain](../../../.local/benchmarks/me4-p95-holdouts/soft-direct.json) · [Wording checks](../../../.local/benchmarks/me4-p95-holdouts/direct-challenges.json)

In a second, real-time replay through the installed Silero, Deepgram, SmartTurn and media controller, every side clip reached a final transcript. All seven were discarded without a commit or listening cue, up from six in the preceding run. All eight synthesized direct clips produced a commit with no discarded speech. Six multi-sentence prompts produced two commits. The 113-clip acceptance figure above measures the addressee check on complete transcripts. [Full-path side clips](../../../.local/benchmarks/me4-p95-holdouts/full-media-side.json) · [Full-path direct wording checks](../../../.local/benchmarks/me4-p95-holdouts/full-media-direct-roomy.json)

## Regression checks

All 16 ME4 host tests and all seven Rust session tests passed. The installed native benchmark passed 15 Python and four Node tests, plus 26 selected checkout Python tests and 12 Node tests, with zero skips in those suites. Both frozen lecture-page checks retrieved their expected pages. The control simulation, byte-compilation, rustfmt and Clippy passed. The configuration check matched Beemo's voice fingerprints and reported Pi-fast, Deepgram and Piper 1.4.2. [Host tests](../../../.local/benchmarks/me4-p95-holdouts/checks/host.log) · [Native suite](../../../.local/benchmarks/me4-p95-holdouts/checks/native.log) · [Rust tests](../../../.local/benchmarks/me4-p95-holdouts/checks/rust.log) · [Configuration check](../../../.local/benchmarks/me4-p95-holdouts/checks/doctor.log)

Checkout-wide Python discovery ran 444 tests with 12 failures, 81 errors and two skips. The v1 selection ran 414 tests with 11 failures, 78 errors and two skips. Checkout Node passed 37/39 with zero skips. Every current failing test identity was also present in the comparator logs. Ten previous Python failure records involving website or preview tests did not recur. [Comparison with the preceding suite](../../../.local/benchmarks/me4-p95-holdouts/checks/comparison.json)
