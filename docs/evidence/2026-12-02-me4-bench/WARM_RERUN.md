# Warm Beemo voice and ten-page retrieval

The December 2 rerun used the same Windows workstation, digital voice transport, benchmark seeds, RAG question IDs, corpus and grading procedure as the [original benchmark](README.md) and [Pi baseline](PI_DIAGNOSIS.md). The voice console used Deepgram, the installed Beemo Piper voice, and the configured Pi foreground (`pi-fast`, `openai-codex`, `gpt-6-luna`). The course wrapper restarted the application between recordings in both runs. The voice and document runs overlapped on the workstation.

## Digital voice

The unchanged course runner at `57eaddbc188ce9a19b8fd002b575f703426956f4` used seed 231, ten phrases repeated three times, three duplex rounds and direct digital PCM. Both runs completed 59/60 scheduled items and scored 71/72 recording variants with faster-whisper small, semantic judging and UTMOS disabled. The new run disconnected at the start of the third-round synthetic-pause trial and reconnected for the next item. The old run disconnected on a different trial. No physical microphone, speaker or Raspberry Pi participated.

| Course measure | Before | After |
|---|---:|---:|
| Measurable end-to-end replies | 11/30 | 28/30 |
| End-to-end mean / p95 | 6.09 / 8.03 s | 4.13 / 5.02 s |
| Playback callbacks / extra timings recovered from recorded audio | 9 / 2 | 26 / 2 |
| Deepgram final, mean / p95 | 1.14 / 1.31 s (29) | 1.03 / 1.23 s (30) |
| Foreground first token, mean / p95 | No marks | 1.85 / 2.32 s (27) |
| Piper request to first PCM, mean / p95 | 1.39 / 1.79 s (15) | 0.21 / 0.35 s (27) |
| ASR word error rate | 8.91% (29) | 9.18% (30) |
| Missed explicit turns | 3/3 | 1/3 |
| False turns | 0/6 | 3/6 |
| Barge-in p95 | 0.28 s (1) | 0.31 s (2) |

Both runs produced a playback callback on eight identical phrase/repetition pairs. All eight were faster after the change, with a median paired saving of 3.01 s. An independent onset comparison on the digital recordings found seven of nine matched pairs faster. The three painting recordings all contained on-topic advice, up from zero. The three scored false turns contained answers to background speech, side talk and TV/radio. The baseline captured short speech on two of those same clips despite its 0/6 false-turn score. [Course scorecard](../../../.local/fd-benchmark-20261107/runs/me4-windows/2026-12-02_01-10-43/results.html) · [Matched trials and recording transcripts](../../../.local/benchmarks/me4-20261202/voice-rerun-20261202-011038/paired-results.json)

The median ASR-final-to-Piper-request interval fell from 4.87 s (17 requests) to 2.62 s (27). Median Piper time to first PCM fell from 1.30 s (15) to 0.20 s (27). Median first-PCM-to-output remained about half a second. Of the four new phrases without an output callback, two recordings ended 0.71 s after Pi dispatch. One ended 7.10 s after dispatch without a first-token mark, and another ended 0.24 s after first PCM. The configured Pi worker independently reviewed the scorecard. The earlier run lacked first-token marks, so these traces cannot isolate a change in model inference speed. [Stage intervals and sample sizes](../../../.local/benchmarks/me4-20261202/voice-rerun-20261202-011038/stage-comparison.json) · [Pi review](../../../.local/benchmarks/me4-20261202/voice-rerun-20261202-011038/pi-review.txt)

A separate post-score replay of the four original diagnostic prompts timed real Pi generation, release through the Rust validator and synthesis by the installed Beemo Piper worker. All four first segments passed before the terminal presentation. For painting, validation occurred at 2.81 s, first PCM at 2.98 s and the terminal result at 6.38 s. On the other three, the terminal result arrived while Piper synthesized the first buffer. This probe began at committed text and ended at a buffer. The course recordings above measure delivery. [Four segment traces](../../../.local/benchmarks/me4-20261202/voice-rerun-20261202-011038/segment-probe.jsonl)

## Document retrieval

All 533 English ViDoRe questions returned ten distinct pages, with zero retrieval errors. For PDF lectures the deduplication key is the archive member and physical page. For the benchmark each Markdown file represents one page. The generator received four excerpts on every end-to-end practice request.

| Full set | Questions | Recall@10 before → after | nDCG@10 before → after (0–100) | Queries with zero relevant pages before → after | Median retrieval time before → after |
|---|---:|---:|---:|---:|---:|
| Computer science | 215 | 44.06% → 64.36% | 48.81 → 59.92 | 24 → 11 | 9.58 → 22.74 ms |
| HR | 318 | 32.93% → 50.90% | 33.83 → 43.29 | 104 → 51 | 11.72 → 24.63 ms |

On the 20 matched end-to-end questions, the new top ten included at least one labeled relevant page for all 20, up from 19. At the four-excerpt limit, both runs supplied all labeled pages for five questions, some for fourteen, and none for one. Thirteen questions had identical top-four rankings. On the installed lecture collection, “How do I get started with painting?” now supplied zero excerpts. “How do I get started with convolution?” ranked ten PDF pages and supplied four excerpts. [Full retrieval scores](../../../.local/benchmarks/me4-20261202/ranked-pages-rerun-0109/pi-fast/full-retrieval.json) · [Coverage on the practice questions](../../../.local/benchmarks/me4-20261202/ranked-pages-rerun-0109/practice-evidence-coverage.json)

## Answer quality

The Pi replay used the same 70 practice requests and the same GPT-4.1 judge as the Pi baseline. End-to-end correctness rose from **8/20 to 9/20**. Two answers became correct and one previously correct answer lost credit. Correct answers with supplied reference pages stayed at **7/20**. CRAG stayed at **2 accurate, 2 hallucinated, 6 missing**. New generations and the small sample limit attribution of the one-answer change.

Across 50 Pi answer requests, application errors rose from 8 to 10. All ten rejected presentations referenced a visual without supplying the speech fallback required for that visual. The text harness starts a foreground process per question. Median and p90 latency to a complete JSON answer went from 8.10/11.02 seconds (27 eligible) to 8.72/13.49 seconds (29 eligible). Both judge runs completed without failed calls. [Pi replay](../../../.local/benchmarks/me4-20261202/ranked-pages-rerun-0109/pi-fast/runs/pi-current/20261202-011105/report.html)

The direct Responses control also answered the same 70 requests. Its end-to-end score went from 8/20 to 9/20, supplied-page answers went from 11/20 to 7/20, and CRAG went from 3/2/5 to 4/2/4 accurate/hallucinated/missing. Ten of its 50 answer requests failed application validation, up from seven. Nine omitted accessible fallback speech and one omitted grounded references. The unchanged supplied-page condition also varied between runs. [Direct Responses replay](../../../.local/benchmarks/me4-20261202/ranked-pages-rerun-0109/responses/runs/me4-windows/20261202-011935/report.html) · [Paired scores and question IDs](../../../.local/benchmarks/me4-20261202/ranked-pages-rerun-0109/comparison.json)

## Native verification

The native benchmark passed 32 Python and 16 Node tests and both frozen lecture-page cases. The seven Rust session tests passed, including stale epochs, unauthorized citations, a contradictory terminal answer, interruption and duplicate playback prevention. Rustfmt and Clippy passed. The control demo and compileall passed. Serena resolved the Rust `Session` symbol through rust-analyzer 1.100.1. [Native benchmark log](../../../.local/benchmarks/me4-startup-checks-20261202-011127/native.log)

| Windows checkout suite | Failure reports | Error reports | Skipped | Total |
|---|---:|---:|---:|---:|
| Full Python | 18 | 85 | 2 | 439 |
| Python v1 | 17 | 82 | 2 | 409 |
| Full Node | 2 | 0 | 0 | 39 |

Python can report multiple subtest or teardown errors for one test. The earlier
table subtracted individual reports from tests run and understated how many
test methods passed. The table above gives the original runner totals.

Every Python failure and error matched an entry in the earlier Windows run. The same two Node tests failed. Existing failures include POSIX-only filesystem/process assumptions and legacy shell launchers. The two Python skips concern the standalone Pi CLI fixture and local Tesseract. [Full Python log](../../../.local/benchmarks/me4-startup-checks-20261202-011127/full.log) · [v1 log](../../../.local/benchmarks/me4-startup-checks-20261202-011127/v1.log) · [Node log](../../../.local/benchmarks/me4-startup-checks-20261202-011127/node.log)
