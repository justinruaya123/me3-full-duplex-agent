# Beemo voice-first document qualification · December 3, 2026

**On the development Mac, the candidate supplied the required source and exact spoken clause on 80/80 answerable turns, compared with 49/80 on the reviewed main. All 48 expected abstentions were correct, compared with 32/48. Raw evidence retrieval was slower.** Physical Pi performance, acoustic onset and live provider quality remain **not measured**.

## Revision and scope

The reviewed commit and freshly fetched `origin/main` both resolved to `b66d1e12a734a278d7eb6c8d85d72a8c3277df23`. This linked worktree initially selected `hermes/beemo-default-start` at `8083583`, with seven commits unique to it and 22 unique to reviewed main. It had no tracked modifications. Work proceeded on the local branch `hermes/voice-first-rag-pi5` from the fetched main. The prior branch, local main, operator environment and existing private index remain available. Local ignored models and matching installed dependency trees supplied the offline tests.

Tasks 0–7 and the portable qualification work in task 9 are implemented. The paired text measurements use `970ee8d`. The payload-free trace uses `979a638`. The implementation through the image-observation path is `d8f0d5e`. Subsequent commits package evidence and documentation. Optional task 8, including INT8, learned compilation, ANN and a new Rust scorer, was deferred. All commits are local. The runner entry points, corpus generator and split are versioned. [Reproduction](../../../benchmarks/voice_rag/README.md) · [Frozen manifest](../../../benchmarks/voice_rag/manifest.json)

## Behavior and profile compatibility

| Path | Implemented and qualified behavior |
| --- | --- |
| Committed input and focus | Rust binds intent, original transcript, resolved query and source grants to the session, owner scope, revision and optional epoch. A completed segment or an explicit current-packet source selection establishes focus. An interrupted answer cannot supply the referent for a subsequent vague request. |
| Local retrieval | Actual-tokenizer windows include short semantic titles, original offsets, separate OCR lineage and index fingerprints. Hybrid search scopes before ranking. A bounded worker packs up to four parents, including requested roles, and reopens the source before incremental and terminal admission. Files displays the served excerpts. |
| Local document speech | Default composition uses attributed local excerpts. Model proposals require the existing configured foreground and explicit evidence opt-in. Records carry exact span handles, with a host check for complete supported sentences, qualifications, units and signs. A small decimal add/subtract grammar supports literal, same-unit source operands. Harder arithmetic can abstain. |
| Cascaded speech | The existing speech authority admits a complete grounded segment and fences its terminal repeat. Accounted, nonzero callback-drained PCM can generate a completed receipt. Partial or unknown playback supplies no completed focus. The voice assets and configured Whisper/Kokoro routes remain available. |
| Native Live | A recognized document cue or Rust private turn clears queued audio and fences subsequent untagged provider audio and captions on that transport. **Ordinary Live can play provider audio before the first cue.** Explicit `ME4_LIVE_DOCUMENT_MODE=1` fences output from startup, while microphone input still follows the configured Live profile. Local automatic retrieval requires eligible owner verification, a committed input and matched delegation. Native grounded results appear in the local interface. |
| Graphical console / Files | `start.py` retains the graphical launch. `/select S1` selects an item in the current displayed packet. Hovering or writing to the console does not establish delivery. The replay deliberately simulates receipts to exercise follow-ups. |
| Provider and tools | Schema-capable terminal and streaming adapters use the same grant checks. One `read_more` can target an existing anchor or authorized role using the remaining local budget. A `research` decision can propose the existing task route. Durable jobs, foreground cancellation and playback cancellation retain separate controls. Explicit public halves of mixed requests use the user-supplied public query only. |

Schema v1 wraps existing PresentationV1. Model output cannot mint packets or receipts. Verified source membership is a deterministic property. Real diagram interpretation and answer usefulness need separate evaluation. The opt-in visual observer binds a single original page, image digest, span and turn to a finite, explicitly attributed direction. A text-only provider cannot inspect an image. [Protocol and adapter matrix](../../../contracts/README.md) · [Architecture D6 and decision R14](../../ARCHITECTURE_REVIEW.md) · [Image transport fixtures](visual-supplement.md)

## Paired measurements on the Mac

The replay indexed 54 synthetic documents across 18 grouped families. Two were development families and 16 supplied the 128 scored turns. The two implementations used the same pinned float32 model, source bytes, queries and four-parent cap. The short documents fit both text budgets. The baseline used its existing reader and a fixed terminal excerpt composer. The candidate used its real local extractive path. Typed Rust stdio events exercised the real host and controller. The scorer required the expected exact clause in admitted speech and in the cited source. It kept missing and failed results in the denominator.

| Test, paired denominator | Reviewed main | Candidate |
| --- | ---: | ---: |
| Controller presented a terminal response, 128 | 128 | 128 |
| Supported answer with exact attributed numbers/conditions, 80 | 49 | 80 |
| Correct expected abstention, 48 | 32 | 48 |
| Topic carried from slides to textbook, 16 | 0 | 16 |
| Both source roles in the spoken comparison, 16 | 1 | 16 |
| Expected source/span instances actually attributed, 96 | 65 | 96 |
| Direct offset / table qualification / explicit 2025 version, 16 each | 16 / 16 / 16 | 16 / 16 / 16 |
| Raw current-transcript retrieval only, expected spans retained out of 96 | 66 | 80 |
| Raw evidence wall time, median / p95 of all 128 requests | 5.796 / 12.316 ms | 8.463 / 17.286 ms |
| Typed dispatch through accepted presentation, median / p95 of all 128 | 7.767 / 14.797 ms | 11.324 / 20.996 ms |
| Raw replay process CPU / wall time for the 128 requests | 3.060 / 0.855 s | 1.082 / 1.124 s |
| Raw process peak RSS including model/build | 273.8 MiB | 274.5 MiB |
| Initial index build, 54 ready / zero skipped | 0.414 s | 0.519 s |

The paired answer rate gained 38.75 percentage points, with 31 improved and zero lost turns. A 10,000-draw paired bootstrap resampling the sixteen entire families gave a 95% interval of 36.25 to 40.00 points. For comparisons the gain was 93.75 points, interval 81.25 to 100. These intervals describe variation among the available synthetic families. The prompts repeat templates, and failures from this set were inspected during development. A blind generalization or generative-model quality claim would need independent data. The p95 values in the table are for the mixed 128-turn workloads, including abstentions. Their individual answerable, visual and follow-up strata each have fewer than 100 observations. There were zero missing presentations and zero raw replay errors. No audible-onset or successful-answer-only p95 is inferred.

For example, the Alder family requires the slides' negative offset and the reference book's separate frequency condition. In the baseline, possession of a slide alone failed the comparison. For the interruption case the candidate returned `undelivered_focus` after the interrupted 2025 reply. A request for the missing CS 999 scope returned a clarification. The comparison rubric also rejects an otherwise matching phrase attributed to a different file. [Per-turn baseline](conversation-baseline.json) · [Per-turn candidate](conversation-candidate.json) · [Paired intervals](paired.json)

The task-0 raw baseline is retained separately. Runtime levels varied between passes. The matched repeat above used baseline then candidate sequentially on the Mac. Generation IDs, raw timings, RSS, asset, manifest and corpus fingerprints are in the receipts. [Frozen initial baseline](baseline.json) · [Matched baseline](baseline-matched.json) · [Matched candidate](candidate.json)

### Stage costs, OCR and retrieval continuity

In a separate instrumented typed replay, the candidate prepared and admitted 80 packets and clarified 48 requests. Median measured stage times were **5.714 ms for query encoding, 1.416 ms for candidate search, 0.216 ms for reading around the matched passage, 0.858 ms for source verification, and 1.208 ms for the final recheck**. The median queue wait was 0.268 ms over 176 worker phases. Durations are correlated by opaque key. Typed runs produce no microphone, TTS or playback timestamps. [Stage JSONL](stages.jsonl)

The separate lower-level packing replay used 64 standalone questions and 80 required source occurrences. It recovered 66/80 at four and 68/80 at ten. It served 64/80 expected spans. Repeating retrieval gave equal packet contents 64/64 times. This exercises the scoped candidate/packing APIs directly and omits the controller and host’s conversational query resolution. Final rechecks took 0.572 ms median, 0.869 ms maximum on these small warm documents. [Packing results](packing.json)

Six additional image-only pages went through real local Tesseract and MiniLM. Four of four OCR answers correctly attributed the exact identifier, sign, value and unit, two absent identifiers abstained, and two opposite-arrow diagrams abstained with the default local profile. Separate image-capable adapter fixtures checked changed pixels, stale handles and refusal by a text-only adapter. The actual 533-query English ViDoRe page packs and judgments were unavailable locally. The offline adapter ran against supplied-format fixtures. No historical FTS5 score was reused as a MiniLM result. [OCR replay](visual-supplement.json) · [ViDoRe input format and commands](../../../benchmarks/voice_rag/vidore.py)

## Cancellation, indexing and concurrent digital playback

- Across **100** stalled-child replacements, all 100 new operations replied. In-process revocation p95 was **3.375 µs**. From revocation through retiring the old process and receiving its replacement’s reply, p95 was **135.570 ms**. The queue peaked at one pending request, host descriptors returned from 7 to 7 and no worker remained after close. [Replacement observations](cancellation.json)
- An **8-second** Mac smoke combined intake, verified queries, digital PCM and a forced process stall. **69/70** queries supplied evidence with a median of **8.925 ms** among successes. One hit its deadline after process retirement. There were 32 published builds and one in-flight build at cutoff, 160 paced 20-ms playback frames, 29 frames overlapping query and intake, zero short/late digital frames, and zero unreaped observed children. Host descriptors returned from 6 to 6. Peak sampled RSS was **229,015,552 bytes for retrieval**, **236,912,640 for intake**, and **501,514,240 summed** across intake, retrieval and the runner. The sum can double-count shared pages. This does not measure a running browser or physical audio. [Concurrent raw telemetry](../../../benchmarks/voice_rag/evidence/macos-concurrent-smoke.json)
- Two writers and four readers exercised 50 SQLite publications and 400 release attempts on macOS. Of these, 233 matched the same generation and 167 failed closed during replacement. There were zero mixed-generation admissions. Real SQLITE_FULL, crash-before-replace, deleted sources, archive bounds and grant revocation have separate regressions. The linked SQLite is 3.50.4. The collection uses immutable rollback-journal builds and refuses publication over unexplained journal sidecars. [Storage and migration](index.md)

## Verification

The installed Python environment, cached Chromium, matching local Node dependencies and locked Cargo dependencies were used. Loopback HTTP was available for the preview and browser tests. Tests below were refreshed after the final code change `d8f0d5e`. The Python discovery rows overlap. An additional typed replay at `7870782` reproduced all 128 per-turn outcomes from the candidate receipt, including the attributed source spans.

| Command or check | Collected | Passed | Skipped | Failed / errors | Wall time |
| --- | ---: | ---: | ---: | ---: | ---: |
| `python -m unittest discover -s tests -v` | 695 | 693 | 2 | 0 / 0 | 73.64 s |
| `python -m unittest discover -s tests -p '*v1.py' -v` | 665 | 663 | 2 | 0 / 0 | 74.48 s |
| `python -m unittest discover -s tests -p 'test_rag_*v1.py' -v` | 75 | 75 | 0 | 0 / 0 | 3.39 s |
| `node --test tests/*.test.mjs` | 132 | 132 | 0 | 0 / 0 | 3.78 s |
| `cargo test --workspace --locked` | 26 | 26 | 0 | 0 / 0 | 0.78 s |
| Benchmark scorer, family-bootstrap and load-harness unit checks | 6 | 6 | 0 | 0 / 0 | 0.06 s unittest time |

Both Python skips require an installed Windows Beemo release. The methods are `test_cascaded_capture_waits_for_foreground_ready` and `test_quit_exits_even_if_terminal_input_stays_open`. Cargo formatting and Clippy with warnings denied passed, as did Python byte compilation. The duplex simulator passed five control checks, including preserving a durable job across speech stop. No inherited test failure remained in the installed Mac suite.

The native Beemo benchmark’s portable fixture mode ran the same bundled checks with installed local assets. The bundled Python suite ran 17 methods (16 passed and one Windows Node environment skip). The selected checkout Python suite passed 27/27. Its two Node groups passed 6/6 and 13/13. The real pinned Piper voice rendered a nonzero mic-check waveform locally. Existing private PDF fixtures returned both expected page pairs in separate process-inclusive runs of 450 and 308 ms. The committed evidence contains no private PDF pages. The Windows installation entry point, live voice endpoints and physical microphone/speaker were not exercised.

During implementation tests exposed lost named-file boundaries, incomplete comparison coverage, a changed unit accepted with a valid citation, and receipt bookkeeping accessed before initialization on voice stop. Each has a regression. Early broad runs also encountered missing locally installed renderer/voice assets and restricted preview sockets. Verification above used the matching local dependencies and loopback. Model and provider tests used pinned local inference or synthetic transports; there were zero live external provider attempts.

## Runtime and remaining acceptance gates

The development machine was an Apple M2 with 8 logical CPUs, 16 GiB RAM, macOS 26.5.2 arm64, Python 3.13.6, NumPy 2.5.4, tokenizers 0.23.3 and ONNX Runtime 1.31.1. The reference embedder runs 384-dimensional normalized float32 mean pooling with a 256-token limit. The candidate uses sequential CPU inference, one intra-op/inter-op thread, no spinning, batch one, one heavy intake worker and a 32 MiB dense cache cap. The model revision is `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. Full weight/tokenizer hashes, encoder fingerprint and a verified compatible scratch index are in the [doctor and rollback receipt](migration.json).

| Gate | Status |
| --- | --- |
| Pi 5 model, installed RAM, OS/storage, cooling, supply, microphone, speaker and Hailo state | No physical board was available. All are **not measured**. The 4 GB active-cooled board is the qualification target. |
| Pi 200 ms text / 500 ms visual evidence p95, 512 MiB retrieval RSS, 1 vs 2 ONNX threads | **Not measured on Pi.** The configurable default remains one thread. |
| Pi 30-minute load, thermal flags and device underruns | Runnable 1,800-second workload and hardware manifest shipped. On-device execution remains open. |
| First grounded audible onset, 10% non-inferiority, speaker-stop latency | **Not measured.** Local Piper synthesis, software callbacks, and a digital PCM buffer were exercised separately. |
| Streaming provider, native Live and independent-owner verification | Scripted transport and authority tests passed. No new live provider call was made or failed during qualification. No claim of native acoustic parity. |
| Linux / Windows | No usable local Linux VM or container daemon or installed Windows release. Mac ran portable/platform fixtures. Native OS-specific execution remains open. |
| Held-out ViDoRe and general model quality | The 533-query MiniLM score, blinded human judgment and production vision accuracy remain open. |

The local-only cutover rehearsal built two independent private caches from the same synthetic files, queried the baseline, queried the candidate, and selected the baseline again. Both baseline reads returned the original generation and source selection. For a managed rollout, stop the watcher, build to a fresh private cache, select it with `ME4_FILES_CACHE`, then run `bmod doctor --rag`. To roll back, select the saved checkout and its original cache together. Do not use the only working cache for a migration rehearsal. The operator’s real index was not migrated during this work. [Setup and rollback procedure](../../SETUP.md) · [Pi qualification harness](../../../benchmarks/voice_rag/QUALIFICATION.md) · [Acoustic procedure](../../RASPBERRY_PI_TESTING.md)
