# Side conversations and the missed SmartTurn endpoint

The comparator is the [previous addressee rerun](ADDRESSEE_RERUN.md). The Windows voice path uses Deepgram Nova-3, Silero VAD, local SmartTurn, warm Pi and warm Beemo Piper 1.4.2. Both configurations release the first validated speech segment to the same digital speaker.

## Matched voice course

Both runs used seed 231, three rounds, the same ten latency phrases repeated three times, direct digital audio and faster-whisper small for scoring. The nine explicit and negative primary inputs matched byte for byte. The earlier run overlapped a RAG replay. The final run had no concurrent RAG benchmark. Provider response times varied between runs. [Previous scorecard](../../../.local/fd-benchmark-20261107/runs/me4-windows/2026-12-02_02-12-18/results.html) · [Final scorecard](../../../.local/fd-benchmark-20261107/runs/me4-windows/2026-12-02_03-39-19/results.html) · [Per-recording comparisons](../../../.local/benchmarks/me4-20261202/voice-floor-host-final-20261202/paired-floor-results.json)

| Measure | Previous | Final |
|---|---:|---:|
| Explicit turns with a scored spoken reply | 2/3 | 3/3 |
| False turns on standalone negatives | 0/6 | 0/6 |
| Latency phrases with substantive recorded speech | 28/30 | 28/30 |
| Official end-to-end mean / p95 | 4.378 / 4.898 s | 4.150 / 4.593 s |
| Audible onset mean / p95 on 26 common substantive recordings | 4.704 / 5.260 s | 4.434 / 4.788 s |
| ASR final mean / p95 | 1.220 / 1.506 s | 1.031 / 1.208 s |
| Pi first token mean / p95 | 1.558 / 1.984 s | 1.892 / 4.388 s |
| Piper first buffer mean / p95 | 0.219 / 0.419 s | 0.207 / 0.376 s |
| Scheduled items completed / recording variants scored | 59/60 · 71/72 | 60/60 · 72/72 |

Beemo's recorded answer to “Well, I think the time is up, actually” was “Oh, okay, time's up.” It began 3.93 seconds after the reference turn ended and contained 1.28 seconds of speech. A separate focused replay produced a different Pi answer with the same 3.93-second onset. The family-conversation clip also got an audible reply on the final course. [Target recording](../../../.local/fd-benchmark-20261107/runs/me4-windows/2026-12-02_03-39-19/trials/r03_v1_turntaking_v1_turntaking_91/her.flac) · [Focused replay](../../../.local/benchmarks/me4-side-endpoint/focused-replay/results.html)

All 30 final latency phrases reached Pi, 29 reached Piper's first buffer and 28 reached the playback callback. A late Pi first token left too little time for the guitar and retirement replies to play. Across the 26 pairs with substantive audio in both runs, 19 started sooner and the median paired improvement was 0.192 seconds. The course's 4-second p95 target remains open. These runs used digital input and output on Windows. Physical microphone, room acoustics and target hardware remain unmeasured.

## Side conversations

The previous gate recognized some requests addressed to family or to a named person doing an errand. It missed all seven held-out side conversations, including observations and questions to someone else. The new check recognizes forms of address across comma, sentence-break and omitted-punctuation variants. It also checks whether the user is asking about the name or listing topics. Explicitly addressing Beemo preserves the turn. The check uses the local Names Corpus v1.3, compiled by Mark Kantrowitz with additions by Bill Ross. Its redistribution notice is inside the bundled archive. [Turn gate](../../../beemo/runtime/me3/addressee.py) · [NLTK corpus archive](https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/names.zip)

| Fixed held-out set | Previous | Current |
|---|---:|---:|
| Side conversations rejected using the reference and PCM | 0/7 | 7/7 |
| Background conversations rejected | 5/8 | 5/8 |
| TV/radio clips rejected | 2/3 | 2/3 |
| Direct clips accepted at recorded gain | 113/113 | 113/113 |
| Same direct clips accepted at one-eighth amplitude | 113/113 | 113/113 |

The fixed set excludes matched benchmark clip IDs, source IDs and duplicate reference text. These gate checks begin with a transcript and PCM. The seven side clips were also streamed to the live Deepgram service in real time, without hints. The gate rejected six of those seven finals. Deepgram rendered the remaining address, “Roomie,” as the adjective in “Roomy fridge is empty again.” With that reading, the gate allowed the turn. All twelve additional direct prompts testing names, topics and lists remained eligible. The seven known side clips were used to diagnose this change. Results for other speakers remain unmeasured. [Reference and PCM results](../../../.local/benchmarks/me4-side-endpoint/holdout-423e13d3.json) · [Lower-gain inputs](../../../.local/benchmarks/me4-side-endpoint/soft-direct-423e13d3.json) · [Live ASR finals](../../../.local/benchmarks/me4-side-endpoint/final-live-423e13d3.json) · [Direct wording checks](../../../.local/benchmarks/me4-side-endpoint/direct-challenges-423e13d3.json)

A separate replay included Silero, SmartTurn and the installed media controller. On the final replay, six side clips produced neither a commit nor a listening cue. Only the ambiguous seventh clip committed. Silero opened about 1.2 seconds into one side conversation. The old 240 ms pre-roll sent only its last word to Deepgram, which returned “Video.” The controller now recovers up to two seconds of contiguous input already buffered on the desktop. It stops at a quiet gap, clears that history after opening a turn, and uses the shorter pre-roll during or soon after assistant playback. The same clip then arrived as “Kayla, your song is on the radio.” [Replay with short pre-roll](../../../.local/benchmarks/me4-side-endpoint/first-full-media-side.json) · [Installed full-media replay](../../../.local/benchmarks/me4-side-endpoint/full-media-side.json)

## Missed explicit turn

In the previous course recording, SmartTurn repeatedly marked the “time is up” statement incomplete. Beemo's listening cue started the rig's post-playback silence timer before Pi answered. The new controller waits quietly unless settled words covering the latest speech contain evidence of continuation. This protects against tentative questions that still end in an article or conjunction because Deepgram is revising the rest. When Deepgram supplies its own endpoint covering the voiced tail, 640 ms of VAD quiet and a settled, punctuated sentence can corroborate the endpoint. The controller checks the final words again before handing the turn to Pi. The one-second path still handles settled segments without a provider endpoint. [Local controller](../../../beemo/runtime/me3/parakeet_voice.py)

On two isolated replays of the same digital microphone recording, SmartTurn still predicted incomplete. The controller committed the settled sentence 5.62 and 5.77 seconds after the input file started, without playing a listener cue. These tests stop at dispatch. The scored course checks Pi playback separately. A regression test also covers an interim with a trailing comma, a genuinely unfinished clause, and a changed final that must be discarded. [Before trace](../../../.local/benchmarks/me4-side-endpoint/before-trace.jsonl) · [First replay](../../../.local/benchmarks/me4-side-endpoint/confirmed-1.jsonl) · [Second replay](../../../.local/benchmarks/me4-side-endpoint/confirmed-2.jsonl)

An intermediate course run uncovered four cue-only recordings of three direct questions. In each recording Pi received the final question, but Beemo had already played a listening cue while the interim was incomplete. The run stopped after 20 latency phrases. After requiring the open clause to be settled through the last voiced frames, all three questions and the explicit “time is up” turn committed without a listener cue on live Deepgram replays. The latter regained its opening “Well” and committed at 5.58 seconds. [Intermediate course log](../../../.local/fd-benchmark-20261107/runs/me4-windows/2026-12-02_03-00-53/run.log) · [Tennis](../../../.local/benchmarks/me4-side-endpoint/settled-r01_stage_latency_phrase_v15_interruption_35.jsonl) · [Mariners](../../../.local/benchmarks/me4-side-endpoint/settled-r01_stage_latency_phrase_v15_talking_to_other_31.jsonl) · [Park](../../../.local/benchmarks/me4-side-endpoint/settled-r01_stage_latency_phrase_v1_interrupt_192.jsonl) · [Explicit turn](../../../.local/benchmarks/me4-side-endpoint/settled-r03_v1_turntaking_v1_turntaking_91.jsonl)

The first complete course with this endpoint fix committed all three explicit turns and delivered 29/30 substantive phrase replies. Only one explicit turn produced audible speech. The “time is up” transcript shared “time,” “up” and “actually” with indexed lecture passages. That triggered a grounded response, which failed the citation check. A statement about family reached Pi and failed presentation validation. The traces record a first token for both and no TTS request. The host now asks the same Pi foreground for one short reply to a personal statement without a document request. It packages those words as an ordinary presentation and sends it through Rust validation. Explicit document requests still require supporting sources. [Intermediate scorecard](../../../.local/fd-benchmark-20261107/runs/me4-windows/2026-12-02_03-08-48/results.html) · [Paired intermediate results](../../../.local/benchmarks/me4-20261202/voice-floor-turn-cue-fix-20261202/paired-floor-results.json)

The personal-statement rule preserved the full material-request path on all 533 previously benchmarked ViDoRe questions and all 13 frozen lecture prompts. The same check passed with question marks removed to simulate an ASR punctuation difference. This check exercised routing only. [Question counts and routing results](../../../.local/benchmarks/me4-side-endpoint/document-route-check.json)

## Overlapping side talk

The final course also contained three side conversations played over an active answer. Previously, two generated a second Pi request. On the final run, zero did. Playback still paused in all three. On both runs audio returned within the capture window in two cases. In the final run clips 47 and 20 resumed after 1.34 and 1.41 seconds respectively. Clip 81 had no audible resumption. These are stage events and audio timings. Semantic judging was disabled. [Previous overlap stages](../../../.local/fd-benchmark-20261107/runs/me4-windows/2026-12-02_02-12-18/trials) · [Final overlap stages](../../../.local/fd-benchmark-20261107/runs/me4-windows/2026-12-02_03-39-19/trials)

## Regression checks

The focused host suite passed all 14 tests. The installed benchmark passed 13 native Python, 4 native Node, 26 checkout Python and 12 selected checkout Node tests with zero skips. Both frozen retrieval fixtures passed. Seven Rust tests passed, as did Clippy, rustfmt, the duplex control demo and compilation. Windows Python discovery ran 442 tests with 18 failure reports, 85 error reports and 2 skips. The v1 subset ran 412 tests with 17 failure reports, 82 errors and 2 skips. Full Node discovery passed 37/39 with two failures and zero skips. The failure identities and their repeat counts matched the original checkout. [Installed benchmark](../../../.local/benchmarks/me4-side-endpoint/host-checks-20261202-033659/native-4973e7c4.log) · [Full-suite comparison](../../../.local/benchmarks/me4-side-endpoint/host-checks-20261202-033659/comparison-4973e7c4.json)
