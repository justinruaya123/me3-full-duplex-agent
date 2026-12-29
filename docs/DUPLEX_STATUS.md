# Implementation and qualification status

## December 29 · Hermes and Freefall Live planning

[Proposal D7](ARCHITECTURE_REVIEW.md#freefall-live) and the [roadmap](FREEFALL_ROADMAP.md) cover a shared ME3 provider and Hermes connector. The source comparison used ME3 main `e20eac7`, ME4 `90947a9` and Freefall `97f98bf`. No runtime behavior changed. The connector, provider, device actions and microphone path remain unqualified. Prior Beemo measurements apply only to the named baselines.

## December 3 · Voice-first RAG qualification

Rust now binds document intent and delivery focus to the active owner and turn.
The local host ranks and verifies source spans before speech, with one bounded refinement.
On the Mac, 128 paired synthetic turns produced 80/80 supported answers and 48/48
correct abstentions. The reviewed baseline produced 49/80 and 32/48. Raw median
retrieval moved from 5.80 ms to 8.46 ms. An eight-second concurrent digital run had
one retrieval timeout and zero digital PCM underruns. Ordinary native Live can emit
audio before a document cue. Explicit document mode fences that output from startup.
Pi hardware, acoustic onset and the historical 533-query MiniLM score remain unmeasured.
[Qualification report and raw evidence](evidence/2026-12-03-voice-rag-pi5/README.md)

## December 3 · CS 138 course context

The Mac's private Files collection now includes 12 CS 138 slide PDFs and
the ninth edition of Burden and Faires's *Numerical Analysis*. The published
index covers 21 PDFs, 4,325 passages, and 2,519 OCR pages. The build reused
262 OCR pages and existing vectors, and embedded 4,063 new passages.
The expanded vector cache measured 12.74 MiB.

Local retrieval checked CS 138 slides, the textbook, the default 2026 theory
scope, and mixed-context questions. The successful three-context question
supplied Gauss–Seidel evidence from the iterative-methods deck, Jacobi
convergence evidence from the textbook, and receptive-field evidence from
the 2026 CNN deck in one foreground evidence packet. A broader wording
surfaced a generic convergence page in the textbook. Naming the Jacobi
iteration for linear systems retrieved the topical page.
Chrome opened the textbook preview and displayed the three-context packet
with local fixture data.

The full suites passed 464 Python tests with two Windows-only skips,
including 434 passing versioned tests with the same skips, plus 42 Node
tests and seven Rust tests. The duplex simulator and byte compilation passed.

## December 3 · Bounded in-memory file retrieval

The dense scorer retains one published generation's vector matrix and
parent offsets. The 32 MiB cap is per retrieval process. The eight-file,
262-passage index used 809,056 bytes (0.77 MiB). The synthetic 10,000-passage
index used 30,880,000 bytes (29.45 MiB). Larger generations use the SQLite
streaming scorer. Source verification and generation checks still apply.

On the Mac, interleaved queries produced these warm retrieval medians with
the same MiniLM model and SQLite snapshots.

| Local operation | Paired queries | Streaming median | Cached median |
| --- | ---: | ---: | ---: |
| Dense ranking, 262 passages | 95 | 1.96 ms | 0.24 ms |
| Dense ranking, CNN folder | 95 | 0.63 ms | 0.30 ms |
| Text evidence, including query embedding and citation verification | 96 | 12.61 ms | 10.61 ms |
| Visual evidence, including page rendering | 24 | 57.77 ms | 55.46 ms |
| Dense ranking, 10,000 synthetic passages | 47 | 76.26 ms | 1.00 ms |

All dense ranks and evidence packets matched in the paired runs. The first
unscoped fill and ranking took 10.87 ms in one run on the current corpus.
The memory figures count the resident arrays. Physical Pi memory usage
during concurrent voice and agent work remains unmeasured.
Verification passed 462 Python tests with two Windows-only skips, including
432 passing tests and the same two skips in the versioned subset. Node
passed 42 tests and Rust passed seven. The duplex simulator and byte
compilation passed.

## December 3 · Warm Files readers and parallel Mac OCR

The graphical Files window reuses independent branch and preview readers.
In 24 paired requests per operation, the warm-worker benchmark reduced
folder listing median from 47.03 to 0.56 ms and text preview median from
66.67 to 2.99 ms. Each request reopened the current index. The Chrome smoke
opened the 2026 CNN file preview and measured a 2.31 ms median over 12
loopback branch requests. It verified reader recovery after process exit
and cleanup when the window closed.

Mac automatic intake runs up to four isolated OCR processes for uncached
pages. On a 41-page lecture PDF, median cold build time fell from 9.04 to
3.51 seconds across two runs per setting, with identical OCR terms on all
four builds. Cached and bundled OCR still bypass processing and the host
publishes the index only after building the complete generation.

The Rust scorer prototype reduced the current 262-passage dense scan
median from 2.02 to 0.27 ms including the SQLite read. At 10,000 synthetic
passages, it reduced 73.54 to 10.08 ms. All tested dense rankings matched
the existing scorer. The full suites passed 459 Python tests with two
Windows-only skips, 42 Node tests, and seven Rust tests. The duplex
simulator and byte compilation passed.

## December 2 · Default graphical Beemo launch on Mac

`python3 start.py` now prepares the client and opens the shared Beemo
window through `bmod window`. The Mac uses the bundled frontend with a
native PTY. Pi.dev's `/beemo` command opens the same installed launcher.
The Mac startup smoke reused the existing operator environment, opened
with the microphone off, and displayed the eight-file local index. A
second smoke through the Pi command opened the same frontend. The full
suites passed 457 Python tests with two Windows-only skips, 42 Node tests,
and seven Rust tests. The duplex simulator and byte compilation passed.

## December 2 · MiniLM indexing on the Mac

The eight-core Apple M2 benchmark used ONNX Runtime 1.31.1 and the 262
passages from the private `files/` collection in index order. The sweep
covered 37 batch and thread combinations. Eight candidates, including the
previous default, ran three times each in mixed order after warm-up.

| Passages per batch | Inference threads | Median embedding time |
| ---: | ---: | ---: |
| 1 | 4 | 11.92 s |
| 8 | 4 | 14.10 s |
| 4 | 6 | 17.20 s |
| 8 | 2 | 17.72 s |
| 16 (previous default) | 2 | 19.11 s |
| 8 | 6 | 19.13 s |
| 32 | 6 | 24.55 s |
| 8 | 8 | 26.10 s |

The eight-core Apple Silicon profile now uses one passage per batch and
four inference threads. A fresh index with prepared OCR took 5.33 s after
0.16 s of model startup. All eight documents indexed, and all 262 rebuilt
vectors matched the existing index with cosine similarity above 0.99999.
The live index fingerprint still matches the collection. The full suites
passed 456 Python tests with two Windows-only skips, 42 Node tests, and
seven Rust tests. The duplex simulator and byte compilation also passed.

## December 2 · Automatic Beemo file intake

The Mac Beemo worktree now uses the private, Git-ignored `files/` collection.
The local index covers eight lecture documents and 262 passages, using the
prepared OCR and locally computed MiniLM vectors. In the graphical smoke,
adding a synthetic document changed the Files count from eight to nine, and
local hybrid retrieval found the new document. Removing it restored the
eight-file index. No document payload was sent to an embedding provider.
The full suites passed 456 Python tests with two Windows-only skips,
42 Node tests, and seven Rust tests.

## December 2 · Beemo project lecture context

The graphical Files panel and a natural folder question both showed CNN,
MLP, RNN, and Transformer from `versions/2026/theory` in the selected
lecture index. Local retrieval selected four verified 2026 passages for a
CNN example. Fixtures also checked explicit year selection and the Live
prompt catalog. The retrieval check sent no lecture excerpts to a model.
The full suites passed 454 Python tests with two Windows-only skips,
42 Node tests, and seven Rust tests.

## December 2 · ME4 delegate visibility

Agents now shows live worker text and bounded result excerpts. Opening the
monitor reads owner-scoped state and leaves supervisor ownership alone. The
browser smoke submitted a synthetic typed draft through the configured Pi.dev
worker and showed its completed result. The transport smoke opened a Live
WebSocket without microphone audio. Control fixtures verified that an
unconfigured Live delegation returns a reason and submits no job, and that
Agents can read a running job without taking over its SQLite store. Voice
delegation still requires an authenticated speaker verifier and enrollment.
The full suites passed 451 Python tests with two Windows-only skips,
42 Node tests, and seven Rust tests.

## December 2 · Launch Beemo from Pi.dev

The local operator can open the installed graphical Beemo window with
`/beemo`. The installed Pi client discovered the command in both Mac profiles
and executed it through the extension command path. The Beemo Chrome app
remained running and served the graphical ME4 frontend after invocation.

## December 2 · ME4 automatic Live delegation

Beemo matches provider delegation hints to independently committed Whisper
turns. An authenticated local speaker verifier checks the enrolled speaker,
addressee and overlap before the turn reaches Rust and Pi. Enrollment starts
from Beemo Settings and is scoped to the microphone session. Pi remains a
local inference worker and system provisioning remains an operator step.
[D5/R13f](ARCHITECTURE_REVIEW.md#d5--me4-replacement-december-1-working-tree-on-2c32c17)

The local control fixtures exercised hint ordering, one-time dispatch,
stale work, unverified speech and the reply path. The full Python suite passed
448 tests with two Windows-only skips. Node passed 39 tests and Rust passed
seven. The browser smoke opened the
graphical Beemo face, displayed the verifier setup state and opened Settings
and Files. The configured Live provider opened and closed a WebSocket without
media. The Mac environment has no speaker verifier configured, so physical
speech, speaker enrollment and end-to-end voice delegation remain open.

## December 2 · Interactive lecture websites after the submitting session closes

The installed ME4 console and the native Beemo Pi launcher each received the
same saved 3D Transformer prompt. The submitting processes exited before
publication. A fresh ME4 console read job `c76a0f09fea944718bc44beaebe0d619`
while running and retrieved its verified website after completion. A new native
bridge for the original chat retrieved job `ee9891593f134ab18840cccef0ac027c`
as completed. Both jobs published revision 1. Earlier trials exposed a Pi
inference failure and model-generated scenes outside the renderer's limits.

Each final site has ten stages with embedded pages from
`versions/2026/theory/transformer/slides/transformer.pdf`. Every embedded
image matched a fresh render of its cited PDF page. On each site at 1280 px
and 390 px, Chromium exercised 37 inspection choices, all source dialogs,
pointer and keyboard rotation, zoom, reset and stage navigation. Six query
calculations per site and viewport matched NumPy at displayed precision.
The desktop and mobile checks recorded zero remote requests and console
errors. Both HTML files matched their publication hashes and ZIP entries.
These were typed, live-provider runs. Local receipts and browser audits are
in `.local/benchmarks/lecture-routing-reconnect/`. [Architecture decision R13e](ARCHITECTURE_REVIEW.md)

## December 2 · Pi reply latency and the “Roomie” side conversation

On the matched Windows digital course, all 30 latency phrases produced recorded speech, up from 28. The previously silent guitar and retirement replies both played. Official end-to-end p95 fell from 4.593 to 3.165 s, and recorded audible-onset p95 fell from 4.782 to 3.777 s. Both runs answered 3/3 explicit turns and stayed silent on 6/6 standalone negatives.

With live Deepgram and Beemo Piper, the installed media controller withheld all seven known side conversations without a listening cue. The same-final gate comparison retained all 113 direct clips. All eight additional direct “roomy” prompts also committed through the media controller. Separate background overlays still triggered new Pi requests on 3/3 course trials. [Matched recordings, held-out results and verification](evidence/2026-12-02-me4-bench/P95_AND_ROOMIE.md)

## December 2 · Side talk and the missed SmartTurn endpoint

The installed Deepgram and Beemo path withheld 6/7 held-out side conversations from live audio and 7/7 using reference transcripts. Deepgram transcribed the remaining “Roomie” address as “Roomy fridge.” All 113 direct clips stayed eligible at recorded and one-eighth amplitude in the reference-transcript gate checks.

The matched Windows digital course completed all 60 scheduled items and scored all 72 recordings. Explicit spoken replies rose from 2/3 to 3/3, including the previously missed “time is up” turn. Standalone false turns stayed at 0/6. Overlapping side talk triggered a second Pi request on 0/3 trials, down from 2/3. Substantive phrase coverage stayed at 28/30. Official end-to-end p95 fell from 4.90 to 4.59 seconds, and p95 audible onset on the 26 common substantive recordings fell from 5.26 to 4.79 seconds. Two late Pi responses exceeded the recording window. [Matched scorecards, recordings, direct-turn checks and remaining limitations](evidence/2026-12-02-me4-bench/SIDE_TALK_ENDPOINT.md)

## December 2 · False turns and accessible Pi answers

On the matched Windows digital course, false turns fell from 3/6 to 0/6. All six negative recordings were silent. Both runs missed the same one of three explicit turns. End-to-end p95 fell from 5.02 to 4.90 s. The official mean rose from 4.13 to 4.38 s as two near-zero cue timings left the measured population. On 24 paired recordings with substantive speech the mean fell from 4.69 to 4.60 s. Quiet and normally recorded direct speech were retained on 113/113 separate inputs at each gain. The gate discarded 7/18 separate unrelated inputs.

Pi returned all 50 document answers on the final replay. Missing-fallback rejections fell from ten to zero. Strict end-to-end correctness went from 9/20 to 12/20. The corpus and all 533 page rankings were identical. [Two matched reruns, paired recordings, test results and limitations](evidence/2026-12-02-me4-bench/ADDRESSEE_RERUN.md)

## December 2 · Warm Pi and Beemo Piper with Deepgram

The Windows digital course rerun yielded 28/30 measurable phrase replies, up from 11/30. End-to-end p95 fell from 8.03 to 5.02 seconds. All eight phrase/repetition pairs with a playback callback in both runs improved. Missed explicit turns fell from 3/3 to 1/3 and false turns rose from 0/6 to 3/6. The 4-second latency target and physical-device qualification remain open.

ME4 returned ten distinct pages on all 533 ViDoRe questions and supplied up to four excerpts to Pi. Recall@10 rose from 44.06% to 64.36% on computer science and from 32.93% to 50.90% on HR. End-to-end Pi correctness moved from 8/20 to 9/20. Ten of 50 answer requests failed visual-fallback validation. [Matched benchmarks, paired measurements and remaining failures](evidence/2026-12-02-me4-bench/WARM_RERUN.md)

## December 2 · Windows ME4 benchmarks

The course voice run completed 59 of 60 scheduled items. Eleven of 30 scheduled stage phrases yielded end-to-end timings, with a mean of 6.09 s and p95 of 8.03 s. ME4 retrieved pages for all 533 English ViDoRe questions. The separately judged RAG practice run scored 8 of 20 end-to-end ViDoRe answers as correct. [Benchmark results, coverage and raw reports](evidence/2026-12-02-me4-bench/README.md)

## December 1 · ME4 replacement trial

The Windows Beemo launcher now starts the Rust session controller. Both Pi.dev
and Hermes completed delegated drafts. The browser displayed an original CNN
lecture page, and one recorded question passed through the committed speech
path to a synthesized answer. Native Live was checked at the transport layer.
The [Windows baseline and remaining gates](BASELINE.md) give the wider test
results. Launch and rollback commands are in [setup](SETUP.md#me4-replacement).

## December 1 · Windows Files view, automatic lecture grounding and setup

The installed Files tab opens beside Agents. A headless Chrome check traversed
folders by hovering, previewed a PDF with an empty turn context, typed a
question into the Pi terminal and observed the supplied excerpts, a decoded
original page image and the checked text attached to the voice agent. The
check passed at 1000 × 720 and 390 × 670. The example CNN question displayed
both page-8 citations. Its live typed probe took 23.3 seconds from Pi launch
through settlement, with zero model-selected tool calls.

A synthetic speech fixture passed through Deepgram as “Explain convolution
in my CNN lecture.” The reader received four teaching-guide pages. The voice
caption showed the checked answer 13.5 seconds after Pi's user-message event,
while the foreground turn was still active. This measures caption availability
for one fixture. Physical speaker latency was not measured.

Native setup succeeded in an empty installation with a fresh Python environment
and npm dependencies. It downloaded and verified Piper, baked all 12 cues,
and loaded Silero and SmartTurn. Repeated setup on the running installation
reused all cues. Restoring the indexed OCR terms by PDF digest into an empty
index, then rebuilding it, recovered 262 pages and both frozen slide/guide
pairs each time. Local retrieval took 656 ms for the CNN case and 707 ms for
the Transformer case in one benchmark run, including Python process startup.

The native benchmark passed 30 Python and 16 Node tests (zero skips in the
selected native tests), the two retrieval cases, the live typed probe, and the
browser check. The Unix launcher fixture is excluded from the native benchmark.
The five duplex simulator checks and Python compilation passed. The checkout
v1 suite ran 393 tests with 11 failures, 78 errors and two skips. Full discovery
ran 423 tests with 12 failures, 81 errors and two skips.

## December 1 · Windows Beemo job notifications and lecture PDFs

The installed Windows launcher loads the D4 lecture extension for the folder
selected by `ME3_LECTURE_SOURCE`. The local reader verified all eight PDF digests
against the transferred SQLite index. The active Windows copy in
`.local/windows-frontend/lecture-index` contains 262 passages, 262 OCR pages,
eight ready files, zero skipped files and no embeddings. Ranking uses SQLite
full-text search. The configured foreground receives the selected page images
when answering a lecture question.

A typed Pi turn using the Windows launcher's tool list and provider selected
`lecture_material` for the CNN orange dots and returned page 8 of both the slide
deck and teaching guide. The Windows supervisor now takes an exclusive native
lock. A live draft completed and its ID was returned by the pending-notices
poll in the same chat. The notification check stopped before acoustic delivery.

On native Windows, 24 collection, lecture-match and supervisor tests passed.
The installed Beemo passed all four Node tests and all five Python tests.
These focused runs skipped zero tests. Of 11 lecture-extension Node tests,
10 passed and the Unix shell launcher test failed, with zero skips.
The five duplex simulator checks passed and Python compilation succeeded.
The checkout-wide v1 run had 392 tests, 11 failures, 78 errors and two skips.
Full discovery had 422 tests, 12 failures, 81 errors and two skips.

## December 1 · Beemo microphone settings on Windows

The local Beemo installation prompts for a compatible microphone each launch.
The Settings dialog also opens from the Pi workspace. An optionally remembered
device is preselected, and each session requires confirmation before PortAudio
resolves the current device index. Capture still requires
turning on the microphone. [D1 microphone path](ARCHITECTURE_REVIEW.md#d1--microphone-selection-in-the-installed-windows-beemo-window)

The focused device tests passed 3/3. Browser checks with real Windows device
enumeration covered the startup chooser, Pi workspace settings, selection across
relaunches and clearing the saved choice. The Windows process pipe passed a
close-command check. Silero, SmartTurn and WebRTC audio processing initialized
with synthetic samples. The pinned local Piper assets verified and 12 clips
were baked. Physical capture and live Deepgram transcription remain unverified.
When the Deepgram key is missing, Settings names the required environment
variable separately from the selected microphone. Beemo rechecks the private
client configuration on the next microphone start.
Standalone committed mic checks receive a direct local reply. The Windows
speech worker receives its required system directory through the existing
environment allowlist. Beemo reports speaker failures independently of capture.
The focused routing and state tests passed 3/3. The installed Beemo Python
tests passed 5/5, including reply synthesis through the native worker.
A synthetic voiced mic check passed through Deepgram and received the local
reply without a model or tool call.
The separate main checkout suite ran 319 tests on Windows with 13 failures,
128 errors and one skip.

## December 1 · Parent retrieval on lecture diagrams (D4 / R10f)

The opt-in file and context commands combine local BM25 with live OpenAI
text-embedding-3-large inference and reopen up to four original pages or
text sections. On four frozen decks with native text, BM25 found all required
pages for 4/13 questions and hybrid found 5/13. With English OCR on 138 pages,
BM25 found 7/13 and hybrid found 6/13. The deeper BM25 parent control matched
the passage baseline on both runs. With OCR, hybrid moved GAN 28 from rank
four to first but lost GAN 22 and 23 on the unconditional training question.
None found the VAE 26–27 point-cloud and decoded-grid pair. These scores
measure page selection before answer generation.
[Methods, per-figure ranks and reproduction](evidence/2026-12-01-parent/README.md)

## December 1 · Lecture retrieval in the normal Pi session (D4 / R10e)

The local trial loaded the MLP, CNN, RNN and Transformer slide decks and
their four official teaching guides from *Deep Learning Experiments*. The
index contains 262 pages from all eight PDFs, including 132 guide pages with
no native text. The first full OCR build took about 18 minutes 31 seconds on
this Mac while other work was running. A warm search selected four
candidates in median 0.67–0.78 ms over ten repetitions per question.
Reopening and verifying those sources brought the medians to 332–467 ms.
Preparing images and calling the configured vision model took additional
time. [Corpus and scoring](evidence/2026-12-01-lecture/README.md) ·
[Search timings](evidence/2026-12-01-lecture/search-times.json)

On two short questions, native text alone retrieved neither complete
slide/guide pair. Adding OCR retrieved both pairs within the four-item
budget. The initial model responses cited two of four required pages. With
the instruction to cite the visible diagram and its explanation separately,
the same questions cited all four. Both guide crops passed the independent
region test. Both diagram crops missed part of the relationship. These are
development examples. The study site shows the original page by default and
lets readers expand the predicted detail. [Initial grades](evidence/2026-12-01-lecture/qa-initial-scores.json) ·
[Second-run grades](evidence/2026-12-01-lecture/qa-tuned-scores.json)

The ordinary installed BMO session used Brave for a public PyTorch question.
In a mixed turn, it displayed the course claims with local PDF pages and the
public documentation URLs. The normal ME3 Pi launcher also returned live
Brave URLs with the folder selected. [Routing receipts](evidence/2026-12-01-lecture/pi-routing.json)

“Make me a website about the different neural nets” produced a self-contained
four-topic site with a slide and teaching guide for every topic. All sixteen
page and crop images matched fresh source renders. Seven of eight automatic
claim paragraphs were fully supported. One RNN paragraph referred to an
unfolded diagram absent from its cited page. A separately labeled edition
removes that sentence and adjusts seven crops. Both sites rendered offline
at widths of 390 and 1440 pixels. [Automatic grades](evidence/2026-12-01-lecture/site-scores.json) ·
[Reviewed edition and edits](evidence/2026-12-01-lecture/reviewed-edits.json)

In the digital speech trial, a 2.82-second Piper recording produced one
Deepgram commit, “Inattention, why does it point at cat?” Replaying that
exact commit in normal BMO yielded two displayed page-7 citations, with both
boxes passing the frozen region test. A stock single-session fixture lost the
word “cat” and asked for clarification. Another single-session test exposed
only the read-only lecture tool, recognized “Explain convolution in my CNN
lecture” exactly, and displayed guide pages 1, 12 and 31. Its answer omitted
the basic weighted sum. Physical audio and natural tool selection from a
microphone on the target device remain unqualified. [Digital voice trials](evidence/2026-12-01-lecture/voice-results.json)

The 30 focused Python tests and 37 checkout Node tests passed. The linked BMO
checkout passed 71 voicechat Node tests and 48 lookup Python tests. Compilation
and the five duplex simulator checks passed. All these runs had zero skips.
The v1 Python run passed 375 of 380 with five failures or errors. The full
installed Python run passed 422 of 426 with four failures or errors. Neither
suite skipped tests. On an isolated recheck of the four full-suite cases, VAD
and stale audio cancellation passed. Subprocess cleanup still raised a
process-group permission error and the speech-startup timeout test still
missed its child PID file. In the v1 recheck one speech-ack timing case
also continued to time out. These failures keep the checkout-wide gate open.

## December 1 · Retrieving figures from speech-like text

The local `FileCollection` search indexed the four LE3 lecture PDFs in fresh
temporary SQLite indexes, once with native text and once with English OCR.
The OCR run processed 138 pages and produced 142 passages. Each query ran
independently with the existing four-passage limit. Ranks are one-based.

| Input text | Expected evidence | Native text | Native text and OCR |
| --- | --- | --- | --- |
| On the VAE slide with four arrows, which KL measures the gap to the evidence? | VAE 14 | Rank 1 | Rank 2 |
| On the vee ay ee slide with four arrows, which kay el measures the gap to the evidence? | VAE 14 | Rank 2 | Outside top four |
| What does the other arrow mean? | VAE 14, assuming the preceding exchange cited it | Outside top four | Outside top four |
| Which slide shows the point cloud and which shows the decoded image grid? | VAE 26 and 27 | Neither page | Neither page |

The follow-up probe deliberately supplied no conversation reference. The
spoken spellings were entered as text. These four examples measure candidate
selection on a familiar corpus. They do not measure ASR, answer quality,
acoustic latency or performance on unseen files.

## November 28 · Production PDF retrieval (D4 / R10c)

The handoff branch adds local English OCR to PDF ingestion. The normal file CLI
indexed all four frozen lecture PDFs (138 pages, 142 passages). With native
text, the top four results contained every required page for 4/13 questions
and covered 8/23 evidence requirements. With OCR enabled the same queries
reached 7/13 questions and 13/23 requirements. Indexing on this Mac took 0.16 s
and 48.13 s respectively. These are retrieval scores. Answer quality and
Raspberry Pi timings require separate runs.

In a separate project-folder launcher check, a previously unseen three-page
scan returned the unique requested page and reopened its original citation.
Regressions cover an OCR-only phrase, changed source bytes, a missing engine,
atomic refresh failure, native-only indexing and an index built with the older
schema. The installed handoff checkout passed 508 v1 and 538 full Python tests,
114 Node tests and five duplex simulator checks. Both Python suites and the
Node suite had zero skips. Compilation passed.

[Production ranks](evidence/2026-11-28-rag/production.json) · [Reproduction](evidence/2026-11-28-rag/README.md) · [Setup on another computer](SETUP.md#local-document-retrieval)

## November 28 · Wake-speaker ownership and Downloads retrieval

The owner-verified microphone profile now requires a committed, clean wake
sample and a separately armed enrollment sample from the same speaker. The
first wake stays in memory until comparison, expiry, mute or session end. A
failed comparison discards the candidate and reference. The accepted enrollment
remains the reference for follow-up turns. [D1 decision R12](ARCHITECTURE_REVIEW.md#d1--wake-speaker-ownership-november-28-working-tree-on-2c32c17)

A digital Pipecat transport trial drove two fixture sources through the normal
ownership pipeline. Source A opened the candidate. Source B's enrollment was
rejected, and a second enrollment command required a fresh wake. A then woke
and enrolled successfully. The controller rejected B's next question and
accepted A's follow-up transcript. The recognizer, turn decisions and verifier
were scripted. The Mac's private client configuration has no wake phrase or
verifier endpoint configured. Physical multi-speaker acceptance remains open.

The installed checkout passed 8 focused ownership tests, 369 v1 tests, 399
tests in full Python discovery, and 26 Node tests. All runs had zero skips.
The five duplex simulation checks and Python compilation passed. The final
Python runs used the project-pinned Chromium headless shell from a temporary
installation.

The Downloads trial exercised a private index of four public lecture PDFs and
a separate pair of synthetic dispatch notes. One live agent request correctly
cited both notes. A 13-question offline comparison measured which original slide
pages reached the evidence budget for lexical retrieval, local embeddings,
neighboring pages, rank fusion and local OCR. [Trial design and measured results](evidence/2026-11-28-rag/README.md)

## November 26 · GPT-Live 1.1 prototype

The Pi terminal exposes `/me3 voice live` as a trusted-room mode. `gpt-live-1.1`
receives continuous microphone audio over its primary WebSocket. ME3 uses local
capture, the configured recognizer and SmartTurn to authorize committed requests.
An OpenAI delegation can select the existing Pi foreground for a matching
committed request. The local controller owns Brave lookup, Pi.dev jobs, and
playback. Configured synthesis reads backend responses through the same speaker
lane. A Live audio burst uses a client playback context. The primary WebSocket
does not label audio by response, so the prototype uses a quiet boundary after
discarding interrupted audio. [D1/D2, R11](ARCHITECTURE_REVIEW.md#d1-and-d2--gpt-live-prototype)

**Matched software transport fixtures.** Four overlap trials ran through
Pipecat with the same scripted VAD events, transcript results and output PCM.
The current trusted-room pipeline cut the old reply for “mm-hmm” and for a
correction. The Live prototype kept the same playback context for “mm-hmm” and
cut the old context for the correction. The same running job revision survived
all four overlaps. Two more Live fixture trials checked that a matching provider
hint reaches the configured foreground only after commit and that an explicit
public query reaches the existing Brave boundary. These are client behavior
checks using fixture inference.

**Baseline with real inference and digital audio.** Three synthesized overlaps
reached the software sink with authenticated loopback MLX Whisper large-v3-turbo,
the configured Pi.dev foreground and client Kokoro. The old playback received
zero PCM frames after the stop request in all three trials.

| Overlap input | Onset to host stop request | What played afterward |
| --- | ---: | --- |
| “Yeah” | 220.3 ms | The old reply did not resume during the observation window. |
| “Mm-hmm” | 206.4 ms | The old reply did not resume, and ASR did not commit the overlap. |
| Correction to snow | 209.4 ms | A new playback context produced audible PCM after the correction committed. |

**Hosted startup.** OpenAI rejected the original 1,000 ms acknowledgment
delay for client delegation. The adapter now requests 800 ms, OpenAI's
documented maximum. A real `gpt-live-1.1` session opened and returned the
final close event. [WebSocket session schema](https://developers.openai.com/api/reference/resources/live/primary-websocket#session-start)

The first hosted overlap runs also exposed a playback queue overrun. During a
provisional pause, OpenAI could deliver more than 32 short PCM packets before
ME3 resumed playback. The queue now caps buffered audio at 16 seconds of
mono PCM16. A regression injects a burst during the pause and requires the
same playback context to resume after the acknowledgment.

**Hosted backchannels after the buffer fix.** Both modes heard the same
generated clips while playing an answer. Neither mode resumed the original
reply for “yeah” or “mm-hmm”. In GPT-Live the last old PCM frame ended about
221 ms after “yeah” onset and 316 ms after “mm-hmm” onset at the software sink.
ME3 produced no committed transcript for either GPT-Live overlap. These are
two digital trials. Acoustic and Raspberry Pi tests remain open.

**Hosted correction after the buffer fix.** In a fresh matched pair, the
baseline's last old PCM frame ended 187.3 ms after the correction began,
compared with 195.1 ms for GPT-Live. Both recognized the request to explain
snow. The baseline played a new reply. GPT-Live generated a snow explanation
in its streamed transcript, but no new PCM reached the sink in that trial.
The local controller committed the correction 4.654 s after onset. A separate
hosted run did produce new PCM after the correction, with the last old frame
ending at 211.2 ms. Its baseline attempt returned Whisper's HTTP 503 capacity
error before reaching overlap. The runner can retry a transient failure once
before overlap, in a fresh session using the same PCM. [Run the comparison](SETUP.md#gpt-live-11-prototype)

**Streaming playback.** A BMO headset session exposed stutter while streaming.
GPT-Live now starts playback with up to 60 ms of buffered audio and uses a
monotonic playback deadline with a small transport lead. This avoids adding
each frame's submission time to its sleep. A digital check received all 150
20 ms frames, with a 20.0 ms median gap and a 21.9 ms maximum gap. The window
was reopened and received microphone frames after the change.

Verification passed 13 dedicated Python tests, 366 v1 tests, 396 in the full
Python suite, and 26 Node tests, with zero skips in each run. The five duplex
simulation checks passed, as did Python compilation.

## November 25 · Project context, visual citations and public search

The project CLI and a typed Pi host command now search `context/`. The operator's working folder on this Mac contains the four LE3 decks and the supplied 516-page Strang PDF. The combined index reports 5 PDFs and 1,459 passages. A scoped Fig. 3.5 question retrieved Strang PDF page 156 (printed page 144) first. The live foreground identified the projection residual as perpendicular to the line and placed a box around the relevant vectors. A separate Brave Web Search restricted to `ocw.mit.edu` returned five distinct MIT sources for “linear algebra projections.” Context questions do not invoke public search.

In the four-deck regression suite, original pixels supported substantive answers on all requested pages for 4/13 questions. ME3 returned eight cited answers, five abstentions and zero protocol errors. The prior native PDF reader returned zero answers. Page retrieval still covered 8/23 required evidence roles, matching the exported-text baseline. On six roles a claim box overlapped the reference by at least 0.30 under best-box matching. The hard VAE answer got both KL terms right but misplaced its first box. A separate live typed Pi host request highlighted the correct equality. The two marked-image interpretations were both correct. Warm search and source verification took a median of 7.73 ms across 130 queries. The complete visual CLI took a median of 5.45 s across 13 questions. [Visual results and screenshots](../LE3/results/visual/report.md) · [Usage](../README.md#read-and-ask-about-local-files)

The installed checkout passed 383 Python tests, including a separately run 353-test v1 subset, 25 Node tests and seven LE3 evaluation tests, with zero skips. Python compilation and five in-memory duplex checks passed. Live Pi CLI and Pi host results cover the configured foreground on this Mac. The HTTP image adapter has a fixture-based transport check. Voice capture, Raspberry Pi and Hailo performance were outside this measurement.

## November 25 · Earlier LE3 slide grounding baseline

The earlier file reader skipped all four source PDFs and both marked PNGs. A
separate export of the slides’ text yielded 141 passages from 137 nonempty
pages. The expected page appeared among the top four for 8 of 23 evidence
roles. Across 13 live questions the configured foreground returned one partial
answer, nine insufficient-evidence responses and three validation errors.
Median warm search and verification was 0.59 ms on this Mac. The complete
question through the CLI took a median 2.37 s. The standalone Codex comparison
used a different model and had rendered slide images available.
[LE3 results, timings and reproduction](../LE3/results/me3/report.md)

## November 24 · File-reading prototype and grounded answers

`./scripts/me3.sh files` indexes a selected UTF-8 file, directory tree or ZIP.
The local index stores passages of up to 1,000 characters. English stemming
and stop-word filtering rank passages and separate clauses of a multipart
question can contribute candidates. Up to four original passages are reopened
and checked against the stored member ordinal, digest and character span.
A rebuild publishes a new generation. Read-only operations in flight reject a
generation change. The terminal uses the local operator account. Voice, shared
chat authorization, OCR and Hailo inference remain separate integration work.
[Usage and formats](../README.md#read-and-ask-about-local-files)

The Mac measured 48 project documents and the project README at `2c32c17`.
The larger corpora add 128 and 512 generated inspection logs. Each corpus used
identical uncompressed contents in both layouts. Times below are milliseconds.

| Files / uncompressed MB | Layout | Read and hash whole corpus, median | Rebuild, median | Search and verify, median / p95 |
| --- | --- | ---: | ---: | ---: |
| 49 / 0.41 | Directory | 2.39 | 18.3 | 0.67 / 0.94 |
| 49 / 0.41 | ZIP | 1.33 | 20.2 | 0.74 / 1.08 |
| 177 / 5.31 | Directory | 9.04 | 155.5 | 1.28 / 8.48 |
| 177 / 5.31 | ZIP | 5.88 | 292.7 | 1.09 / 8.59 |
| 561 / 20.22 | Directory | 24.24 | 614.4 | 1.24 / 32.72 |
| 561 / 20.22 | ZIP | 19.81 | 537.1 | 1.68 / 32.74 |

Each layout had ten full reads and ten rebuilds following an initial build.
For each search timing, ten distinct questions ran twelve times in seeded
order using the normal filesystem cache. Peak process RSS was 38.95 MiB.
The largest ZIP produced 21,023 passages, a 35,938,304-byte index and a
32.68 ms p95 for preparing the evidence prompt before model inference.
[Reproduce the benchmark](evidence/2026-11-24-me4/benchmark_files.py) · [Raw timing distributions and per-query ranks](evidence/2026-11-24-me4/file-benchmark.json)

Exact lookups ranked all four designated sources first at every scale. On
the 49 real documents, the first four passages covered one of three paraphrase
targets and both required lines for a two-source question. On both larger
corpora they covered two of three paraphrases and one of the two required
lines. The absent identifier produced zero hits, while an unsupported
tungsten-rating question still produced four candidates. Returning a real
passage establishes its provenance. Factual support requires checking what it says.

**Live foreground test.** Pi.dev ran the configured `openai-codex/gpt-6-luna`
foreground with tools disabled on two explicitly fictional courier files.
The cross-file question returned Thursday at 15:30 and the sealed-crate,
blue-tag condition. The summary distinguished the old Tuesday plan from the
signed Thursday revision. A price question retrieved both files and returned
zero claims. Each quote and line locator was checked against its source. The
model calls, including Pi session setup and settlement, took 4.93 s, 5.23 s
and 2.91 s respectively (one observation per request). An earlier summary
returned trailing text and failed JSON validation. The three reported runs
used the file-specific system prompt. The user's Markdown handoff was
searched locally in a separate check: the first hit reopened the paragraph
on mask-aware pooling and 384-dimensional vectors at line 52.
[Fictional inputs](evidence/2026-11-24-me4/example-collection/dispatch.md) · [Model answers and exact quotations](evidence/2026-11-24-me4/file-answers.json)

**Installed checkout verification.** All 376 Python tests passed, including
the separately rerun 346-test v1 suite and nine new file-prototype tests.
All 25 Node tests and all seven earlier lexical-trial checks passed.
Each suite reported zero skips. Python compilation and the five duplex
control-simulation checks passed. These measurements cover Mac file I/O and
the three text-only provider requests. The run did not use an accelerator or
capture audio.

## November 24 · ME4 retrieval benchmark and ME3 regression tests

The Mac benchmark used the existing line-based SQLite search and reopened the
original ZIP members for each of the top three candidates. The first corpus
contains 48 Markdown files under `docs` and the root README from the immutable
Git tree `2c32c17`. The second adds 128 generated text members with 65,536 inspection
records containing common query words. The target passages come from documents
outside the four-document development fixture.

| Mac CPU measurement | 49 project documents | 177 documents including generated records |
| --- | ---: | ---: |
| Nonblank lines indexed | 5,048 | 70,584 |
| Uncompressed source / SQLite bytes | 406,798 / 798,720 | 5,310,888 / 10,612,736 |
| Index build, one run | 16.969 ms | 193.581 ms |
| Warm BM25 search p50 / p95 | 0.471 / 2.734 ms | 22.015 / 67.816 ms |
| Warm search with verified reads p50 / p95 | 0.836 / 2.855 ms | 22.174 / 67.924 ms |
| Reopen ZIP and SQLite, search and verify p50 / p95 | 1.135 / 3.203 ms | 23.187 / 69.062 ms |

Each latency distribution contains 120 queries in the same seeded order. The
reopen measurement uses the normal OS file cache. Peak process RSS was
30.56 MiB across both corpus runs, including fixture construction. Both
corpora returned the designated line in their first three matches on **4/4
exact queries**, **0/3 paraphrases**, and **0/2 required lines for one
cross-document question**. A case-sensitive literal filter also found 4/4
exact targets. The absent identifier had zero hits. The unsupported
tungsten-rating question returned three candidates. This is a small
source-retrieval evaluation with no answer generator. The earlier seven-member
fixture reproduced its digest, coverage, ranks and citations.
[Benchmark source](evidence/2026-11-24-me4/benchmark_lexical.py) · [Per-query results](evidence/2026-11-24-me4/benchmark.json)

| Test surface | Passed | Skipped |
| --- | ---: | ---: |
| Main checkout Python, including the 337-test v1 subset rerun | 367 | 0 |
| Main checkout Node | 25 | 0 |
| Linked BMO checkout Python / Node | 322 / 73 | 0 |
| ME4 retrieval regressions | 7 | 0 |

Tests found that Python negative indexing let malformed member or line
coordinates reopen unintended evidence. The trial now rejects out-of-range
coordinates. Both control demos passed all five checks, and the main Python
compile check passed. Two main Node preview tests initially failed under
restricted loopback and passed when rerun with local sockets enabled.
[Retrieval regressions](evidence/2026-11-24-me4/test_lexical_trial.py) · [Test and voice receipts](evidence/2026-11-24-me4/verification.json)

**Offline BMO voice.** The linked checkout's stock `./benchmark.sh cues`
returned failure. It sounded 3/4 expected outgoing cues and recognized 5/5
incoming acknowledgments, with zero false positives across 6 and 3 quiet or
negative cases respectively. In the repeated “explaining” case the runner
renders audio and leaves a listening receipt pending. A diagnostic replay
that called the runtime's `observe_output()` after each render restored the
fourth window's cue. The stock score above retains the miss.

The pinned local BMO Piper model produced non-silent 24 kHz PCM for 20/20
short texts (five sentences repeated four times). Worker readiness took
1,135.02 ms, followed by 143.69 ms to first PCM on the first utterance.
The remaining 19 calls took 55.82 ms median to first PCM. The nearest-rank
p95, 73.26 ms, is the maximum of those 19. This exercised local synthesis
without microphone, speaker, ASR, retrieval, or foreground inference.
The live course benchmark requires authorization to send benchmark audio and
prompts to the configured Deepgram and OpenRouter accounts. No new live run
or Pi/Hailo measurement is included in these results.

To reproduce the retrieval checks and timings in the installed checkout:

```sh
.venv313/bin/python -m unittest discover -s docs/evidence/2026-11-24-me4 -v
.venv313/bin/python docs/evidence/2026-11-24-me4/benchmark_lexical.py
```

## ME4 collection retrieval trial

**November 24, 2026 · local Mac experiment.** The trial builds a fixed ZIP,
indexes each nonblank text line in SQLite FTS5, closes both files, then
searches the reopened read-only index. Each returned citation is checked by
reading the original member and verifying its path, SHA-256 and cited line.
The ZIP contains four English project documents, two different synthetic
`notes.txt` entries and one unsupported image placeholder. It accepts no
external corpus. [Proposal D4](ARCHITECTURE_REVIEW.md#d4--me4-collection-retrieval-november-24-base-2c32c17)

| Check | Observed |
| --- | --- |
| Coverage | 7 members, 6 text-ready, 1 explicitly unsupported. 72,279 uncompressed bytes, 997 indexed lines and 180,224 bytes on disk for SQLite. |
| Expected source line among first 3 | BM25 found 4/6 keyword targets and 0/2 paraphrase targets. Adding a case-sensitive literal filter before the cutoff found 5/6 keyword targets on the same cases. One absent token returned zero candidates. |
| Citation identity | Opening the duplicate by name first failed the digest check. Reopening by ordinal resolved both originals, including member 5, line 151. |
| Timing | 5.905 ms for the index build. For 120 subsequent warm BM25-only queries, p50 was 0.017 ms and p95 was 0.053 ms. The query clock excludes source reopens. Cold-storage latency, peak RAM, voice timing and corpus-scale throughput remain unmeasured. |

The literal filter recovered the file-size limit in `SETUP.md` line 81.
Both lexical modes returned command examples for `ME3_TTS_BACKEND=server`
and missed the explanatory line in the deployment guide. The score above
requires the designated supporting line. These development queries measure
evidence retrieval only. Open surrounding passages and test on an unseen
collection before using a hit to support speech. Reproduce with
`.venv313/bin/python docs/evidence/2026-11-24-me4/lexical_trial.py`.
[Trial source](evidence/2026-11-24-me4/lexical_trial.py) · [Per-query ranks and locators](evidence/2026-11-24-me4/result.json)

**Integration inventory.** At `main@2c32c17`, `pi_host` binds a `SessionFolder`
to the owner and chat. Its flat 64-file, 16 KiB-per-file interface is for named
text reads. `OwnedJobs` and the SQLite `Supervisor` own job state.
`DuplexController._reply` assembles foreground context and `_deliver` gates
speech. `MemoryStore` and `SessionMemory` own retention and recall.
`benchmark.sh` selects a separate BMO voice checkout (`a5d8460` with local
edits at inspection). Its `JobBridge`, `TurnGate`, prompt composer and
session search receipts are relevant integration points. The receipts cover
Brave results. No collection index or shared Hailo owner was found in the
inspected runtime sources. The experiment runs independently of both runtimes.

**Device gate.** The measured host was Mac14,2, 16 GiB, arm64 macOS 26.5.2,
Python 3.13.6, SQLite 3.50.4, with a 245.1 GB SSD (2.7 GB free at inspection).
No local Hailo device node, CLI or Python binding was visible. Zero Hailo jobs
ran. The target board, RAM, storage, firmware, drivers and competing workloads
remain unknown. The November 4 spec names a Pi 4. Raspberry Pi documents the
AI HAT+ for Pi 5 with separate Hailo-8 and 8L variants. [Board specifications](https://www.raspberrypi.com/products/ai-hat/)

On the target, record the board model, RAM, OS, Python, storage and active
workloads, then check `hailortcli --version` and `hailortcli fw-control identify`
before choosing a compiled model. Hailo lists the general MiniLM HEF. The
published graph accepts host embeddings and a mask and returns 128 token
states of width 384. Pin the HEF and tokenizer hashes, inspect the actual
tensor layouts, and compare mask-aware pooled, normalized vectors and
retrieval ranks against a matching CPU reference. Check long queries and
text across window boundaries. Count completed device calls and measure
retrieval and audio underruns with ingestion idle and active. Adapter
correctness and target performance are both open.
[Hailo-8 catalog](https://github.com/hailo-ai/hailo_model_zoo/blob/v2.20.0/docs/public_models/HAILO8/HAILO8_sentence_embedding_generation.rst) · [Graph configuration](https://raw.githubusercontent.com/hailo-ai/hailo_model_zoo/v2.20.0/hailo_model_zoo/cfg/base/all_minilm.yaml) · [Reference pooling](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)

**ME3 baseline.** Installed checkout with local sockets enabled: 337/337 v1
and 367/367 full-suite tests passed, zero skips. The restricted full run
reported 14 failures and 17 errors with local socket access blocked. The five
duplex control-simulation checks and Python compilation passed. The trial
did not exercise a provider, capture audio, or run the class dataset or a Pi.

## November 21 · Deepgram, DeepSeek on Pi.dev and the BMO ONNX voice

The Mac ran the pinned AI231 class harness at `57eaddbc188ce9a19b8fd002b575f703426956f4` with seed 231, three duplex rounds and ten phrases repeated three times. All 30 stage sessions reported Deepgram Nova-3, the DeepSeek V4.1 Flash Nitro profile on local Pi.dev, and CPU Piper with the project BMO voice. The model and configuration hashes matched. This measured direct digital audio on a live worktree that was being edited during the run. Physical capture, Raspberry Pi timing and semantic answer quality remain unmeasured.

The class queue completed **58/60** with no skips. The digital input queue overran in two round-three trials, one talking-to-other case and one v1.5 interruption. The scorer processed **70/72 recording variants**. Speech was detected in **30/30** stage windows. Same-turn answer and playback receipts verified a model reply in **23/30**. The remaining seven played a cached cue. The course corpus had **19 word errors / 207 reference words (9.18%)**.

| Measurement | Observations | Mean | p95 | Course target |
| --- | ---: | ---: | ---: | ---: |
| Official end of turn to first output, including cues | 30 | 3.048 s | 4.887 s | 4.0 s |
| End of turn to verified model-answer audio | 23 | 3.806 s | 4.945 s | — |
| ASR final | 30 | 0.661 s | 1.112 s | 0.8 s |
| Transcript to first model text | 28 | 0.899 s | 2.268 s | 1.5 s |
| TTS request to first PCM | 24 | 1.152 s | 1.372 s | 0.6 s |
| Interruption to playback stop | 3 | 0.305 s | 0.316 s | 0.8 s |

Ordinary turn taking succeeded in 2/3 trials. All three v1 interruptions elicited a response. All three v1.5 backchannel overlaps produced a pause followed by more audio. BMO took 4/6 false turns, including both TV/radio cases. Scripted cue policy hit 4/4 output opportunities with zero false cues in six quiet windows. The classifier recognized 5/5 acknowledgments and kept all three instructions distinct. On a separate three-clip synthesized listening run, both expected BMO cues were recorded 208 ms and 963 ms into their gaps. The verbatim dictation gap stayed quiet. This listening suite was rerun after its first attempt lacked the local Pi executable during a dependency refresh.

**Routing.** In the typed three-turn chat, Pi submitted exactly one draft, answered seven plus five with “12” without calling a tool, then found the same completed job ID and revision. With the same prompts synthesized through BMO and streamed to Deepgram, Pi chose delegation, answered “Twelve” directly and called the status tool. The voice session split the first request into two commits. Both submissions were rejected and status returned empty. The Pi extension requires a live microphone for a job submitted from a voice turn. The class digital device does not grant that authority. The digital link also disconnected in each of these three trials and reconnected between requests. These trials yielded transcripts and model/tool receipts without verified reply recordings.

## November 21 · Historical Whisper/Kokoro class benchmark and spoken routing checks on the Mac

The unchanged class scorer at `57eaddbc188ce9a19b8fd002b575f703426956f4` scored all **60 queue items and 72 recordings**, with zero transport or scoring errors. Run `2026-11-21_06-37-42` used seed 231, three duplex rounds and ten phrases repeated three times. The runner resumed the 24 pending items after the upstream silence prompt. The configured network Whisper endpoint refused the connection. This Mac measurement used a temporary authenticated loopback service with the same Whisper large-v3-turbo model, Pi.dev foreground `gpt-6-luna`, client Kokoro int8 voice 0 and a fresh assistant per recording. The course profile bypassed ownership, used direct digital audio and disabled the content judge and UTMOS.

| Software measurement | Observations | Mean | p95 | Course target |
| --- | ---: | ---: | ---: | ---: |
| VAD end to output mark | 23 | 6.120 s | 7.722 s | 4.0 s |
| ASR final | 30 | 1.528 s | 1.920 s | 0.8 s |
| LLM first text | 30 | 2.448 s | 2.867 s | 1.5 s |
| TTS first PCM | 23 | 2.069 s | 3.951 s | 0.6 s |
| Speech end to recorded reply onset | 21 | 6.212 s | 7.300 s | — |
| Interruption stop | 2 | 0.332 s | 0.346 s | 0.8 s |

**Reply coverage and turn taking.** The recorder detected replies in **21/30** stage windows. All nine misses reached an LLM first-token mark and a TTS request. Two also reached an output mark. Corpus WER was **3 edits / 207 reference words (1.45%)**, within the 15% target. There were zero counted false starts in six pause windows, **0/3** successful ordinary turn-taking trials and **3/6** false turns. Of three v1 interruption trials, only one reached the overlap and it scored no successful response. None of the three official backchannel overlaps played because the initial reply missed its window. Two observed stops provide limited evidence about interruption latency.

**Supplemental digital audio.** The generated “yeah” scenario passed 5/5 checks, including resumption of the same reply and redirection during playback. The generated “mm-hmm” scenario passed 3/5. VAD detected it and Whisper produced provisional “MMM HUM”, but playback did not resume. The later correction reached the foreground after the overlap opportunity had passed. The original worker job survived both scenarios. The self-correction and spoken checkpoint-return scenario passed 2/2. These checks used real ASR and TTS with a fixed foreground reply and a gated worker. Standalone Kokoro first PCM took 2.485 s cold and 1.676 s warm (one request each). The control simulator completed 20/20 foreground requests both idle and with a blocked worker. Physical capture and Raspberry Pi performance remain unmeasured in this run. [Reproduction and report locations](BENCHMARK.md)

**Regression verification.** The installed Python suite passed 367/367, including the separately run v1 subset (337/337). Node passed 25/25 with local preview sockets available. Two preview tests failed during the sandboxed Node attempt. All final runs had zero skips. The control demo and Python compilation passed.

## November 21 · Account-owned Git push (R10, current)

An explicit `/me3 push REPO` or `/me3 publish REPO` uses the active `gh`
account; it no longer opens a second approval prompt. The host verifies
ownership, write permission, the current job revision and manifest. It runs
a real non-force Git push to `bmo-pages` from a temporary worktree. Only a
publish/Pages request also configures Pages. This supersedes the earlier
approval-popup behavior described below.

A live read-only `gh api user` identified the active account. A real Git
transport test against a temporary bare repository covered initial push,
unchanged retry, fast-forward update and removal of an obsolete asset.
GitHub ownership, permission denial and Pages configuration paths used stubbed
API responses. No remote repository was modified in these checks. Installed
verification passed 515 Python tests (485 versioned) and 113 JavaScript
tests, zero skips, plus the five duplex simulation checks and compilation.

## November 21 · Direct native GitHub Pages approval (R10, historical)

`/me3 publish OWNER/REPO` now selects the newest website in the current Pi
chat without model inference. It refuses an unfinished site or a web-stream
session and uses Pi's native confirmation. Existing revision, file hash and
explicit approval gates are shared with conversational publication.

A real project Pi process in a PTY resumed the current chat, resolved its
completed website, displayed the native confirmation for a test destination,
and accepted Escape to cancel. This was a local approval-path smoke test;
no GitHub API calls or live deployment were made during the smoke. Installed
checks passed: 515 full-suite Python tests, 113 JavaScript tests, five duplex
simulator checks and Python compilation, with zero test skips.

## November 21 · Timely website research and explicit GitHub push (D3 / R10)

Recent Pi errors rejected “push it to GitHub” before they opened an approval
prompt. A push request can now name the exact repository in the same turn
without saying “GitHub Pages.” Missing or mismatched destinations,
negated requests, and conversational approval still cannot reach GitHub. A
matching request presents the verified files and destination for interactive
approval; the real Pi terminal continues to use its native prompt.

For recognized website requests needing current public information, the
client sends the scoped public subject to Brave before it submits the build.
The worker receives bounded source material. Named local pages can use
verbatim copy from the current request; browser verification checks that
supplied copy is present and that unrelated personal claims are not added.
A name-only request with no further authorized copy remains a starter.

A live Brave smoke on a synthetic website request returned five URLs.
Publisher regression tests used a stub GitHub API and verified zero API calls
before approval. `gh auth status` succeeded; no live upload or deployment
was attempted. The named-page test used fixture inference and real offline
browser verification. Installed checks passed: 515 Python tests (485
versioned), 112 JavaScript tests, five duplex simulation checks and Python
compilation, with zero test skips. No microphone or acoustic checks were
performed.

## November 21 · GitHub Pages approval in the BMO window (R10)

The companion window presents a native Publish / Cancel dialog over the
current view instead of relying on the streamed Pi terminal. Terminal-only
sessions still use Pi's prompt. The local client binds the decision to the
pending request, checks expiry, and rechecks the turn and verified revision
before calling GitHub.

A headless Chromium test on the Pi exercised the actual loopback WebSocket,
including reconnect with an unanswered prompt, Escape to cancel, and Publish.
Additional tests used fixture decisions and a stubbed GitHub API. No live
GitHub upload, deployment, or acoustic test was run for this change. Installed
verification passed 513 Python tests (483 versioned), 111 JavaScript tests,
five duplex simulation checks and Python compilation, with zero test skips.

## November 21 · BMO questions and Pi requests on Raspberry Pi 5 (D3)

BMO no longer forces a lookup just because a question contains words that are
absent from the chat. Pi judges ordinary stable facts; explicit freshness and
rechecks retain the public-query gate. The host schedules the cached “Searching.”
only at live fetch, not for a cache hit or an ordinary Pi task. A commitment tone
no longer suppresses that cue. User speech or an available answer can preempt it.

Four fresh typed Pi sessions on the board used the configured live foreground,
with memory off and an empty operator profile. A capital question and a polite
rephrasing request used zero tools. A release-version question and a request for
a periodical’s exact issue number each called `web_lookup` once. Both replies
reported what they could not verify. These observations test routing, not general
confidence calibration or the accuracy of every statement. The Piper clip was
generated locally; post-tone playback was tested with a digital callback, not
through the physical microphone and Bluetooth speaker. On the Pi, 511 Python
tests passed (481 in the versioned suite) and 105 JavaScript tests passed, with
zero skips. All five duplex simulation checks and Python compilation passed.

## November 21 · Wake latency and end-of-turn feedback

Five mic wake attempts were transcribed as variants of the name and went to
Pi for a conversational answer. The three cached greetings also started with
344–600 ms of quiet. Confirmed wake-only turns now play a trimmed local clip.
A finished request can receive one 85 ms acknowledgment sound while Pi
answers. An ordinary pause, a stutter and a wake embedded in a request have
separate regression cases.

The Mac replay used newly synthesized input, the class digital rig, live
Deepgram Nova-3 and OpenRouter, and local BMO Piper. Each run used the same
three phrases and an empty private profile. The times below start at the local
VAD end and stop at the first output callback containing the indicated audio.

| Input and measured output | Before | Updated replay 1 | Updated replay 2 |
| --- | ---: | ---: | ---: |
| “Hey BMO” → spoken greeting | 2,498 ms | 499 ms | 440 ms |
| “What is seven plus five?” → first sound of the spoken answer | 3,159 ms | 1,240 ms | 1,102 ms |
| Same question → acknowledgment sound | — | 703 ms | 622 ms |
| “Um” → dispatched turns / output clips | 0 / 0 | 0 / 0 | 0 / 0 |

Both updated answers were “Twelve.” The acknowledgment began 160 and 161 ms
after the controller committed the request. Counting instead from the last
voiced input sample to the first returned sound on the rig clock, the wake
took 1,653 and 1,873 ms, and the question took 921 and 841 ms to its tone.
A third session repeated the wake after the question and hesitation. On
the rig clock, the first greeting took 1,493 ms and the repeat took 755 ms.
On the local VAD clock these took 382 ms and 538 ms. “Twelve” started
1,080 ms after VAD end and “Um” again produced no output.

Before the standby connection change, a digital run lost its second turn to
a two-second capture overrun. The Mac mic also overran when a final flush
took 707 ms and the next handshake blocked capture for a further 1,884 ms.
The client now starts one standby handshake during speech. A regression
holds the old final open and verifies that the new connection cannot take
its audio or transcript. Both tabulated runs completed all three inputs
with this change. In two minutes on the physical Mac mic, eleven utterances
opened and the device reported zero overruns. The longest wait for an ASR
connection at speech onset was 1,015 ms. This observation counts audio activity without grading the
speaker's words or replies. The samples do not establish a p95 or physical
microphone-to-speaker latency. [Current voice path (D1)](ARCHITECTURE_REVIEW.md)

## November 21 · Public questions and foreground computer use

The Mac mic transcript contained a complete question about a person. Pi
offered to look them up, then the local resolver rejected both a confirmation
after a wake turn and a spoken spelling correction before contacting Brave.
An unanswered public question now initiates a lookup. A follow-up can carry
a recently supplied public name, and the current transcript supplies a corrected spelling.

In a fresh project Pi session with an empty owner profile and live OpenRouter,
“Who is Tim Berners-Lee?” returned five Brave Web sources in 6.19 s. After the
name Fe del Mundo was introduced, “Where did she study medicine?” returned
five sources in 3.40 s. “What was her name again?” used the chat in 0.54 s
with zero tool calls. These are individual typed turns measured through the
final reply. The configured route used Brave Web with Pi summarization.

A fresh Mac operator session loaded eight desktop tools from the pinned Pi
computer-use extension. The local arm64 helper responded on protocol 6.
Both Accessibility and Screen Recording were off during preflight. No native
desktop observation or input was exercised. Raspberry Pi hardware is untested.

## November 21 · Name-only website in project Pi

The Mac microphone transcript captured “Can I create a website about myself?”
The original session asked for details, then reported an empty search after a
local tool rejection. Brave received no request from that tool. Pi now uses
the current conversation and private profile to supply a design brief and
display name. A proposed public lookup can ask permission using the known
name. The local worker owns layout and the host verifies the archive.

Two fresh typed replays through the configured OpenRouter foreground and Pi
worker used a fictional profile. The original question and “Make a website
about my name” each produced one website submission, zero searches and a
downloadable ZIP verified at 1280×800 and 390×844. Earlier prompt iterations
asked a follow-up and earlier builds failed verification. A keyboard-focus
regression covered the generated skip link. The queued acknowledgments
described planned copy that the verified name-only pages omitted. These
replays did not measure acoustic turnaround.

## November 21 · Speech stop and delegated-task cancellation

Local audio and supervisor regressions exercise a buffered reply, a late answer
replacing a cue, and a blocked worker with a second job queued. The speaker
pauses at voice onset. A finalized “stop” clears the buffered reply. The Pi
extension consumes the command silently. A committed “stop current task” on
the live microphone path requests cancellation for one job. Interim revisions,
stale commits, recorded input and unconfirmed overlap cannot cancel jobs.

Four generated audio clips went through live Deepgram Nova-3 and the Mac voice
entry point with local Silero and SmartTurn. Both BMO Piper and macOS Samantha
produced “Stop.” and selected the speech-only control. For “stop current task,”
Samantha produced the exact final and selected the task control. Deepgram heard
the BMO clip as “Subcurrent task.” and selected no control. These were fixture
inputs with the supervisor disconnected. The worker-cancellation result comes
from the separate local regression. Physical microphone timing and Raspberry Pi
performance remain unmeasured for these commands.

The installed Mac checkout passed all 498 Python tests, including 468 versioned
tests, and all 102 JavaScript tests, with zero skips. The five duplex simulation
checks and Python compilation also passed.

## November 21 · Current chat, Brave results and edits to ongoing work

The Pi extension previously inserted three old chat excerpts beside a new
message even when none matched. During an active conversation, the ordinary
follow-up now uses the current branch. Explicit cross-chat recall and the
private owner profile are available. Recent Brave excerpts can support a related
follow-up without another confirmation. The old requirement to quote a full
source sentence verbatim on a recheck was removed.

A seven-turn typed Mac session used the project Pi, live OpenRouter, live Brave
and a real local worker. It delegated a packing checklist, answered a question
about Mars, expanded the answer and displayed five linked results for the
requested mission page. A spoken-style edit to the checklist advanced the same
job from revision 1 to 2. A separate arithmetic question returned 13 without
tools. The status tool then read the completed revision containing the headlamp
edit. No turn asked the operator to restate the subject. An independent public
sports question triggered Brave without an explicit request for a search.
Brave Answers returned an entitlement refusal on the configured account. Brave
Web supplied five sources and Pi produced the summary.

The original three input WAVs passed all five digital routing checks again.
On this Mac replay, local VAD end to the first task-specific speaker callback
was 4.260 s for the accepted checklist, 2.207 s for “12” and 2.814 s for the
status of the same completed job. The worker saved a three-step checklist under
60 words. These are individual digital measurements. Target-device and physical
microphone timing remain open.

Chromium exercised an actual result anchor in the companion panel and both
display themes. The 13 original frames passed their pinned hashes. Without
the optional pack, captions and status still work. The active catalog contains
12 BMO speech clips, including the single listening cue “I'm listening.”

Installed Mac verification passed all 494 Python tests, including the 464
versioned tests, and all 101 JavaScript tests. Both suites had zero skips.
The five duplex simulation checks and Python compilation passed.

## November 21 · Three-turn spoken routing on the Mac

The same three input WAVs that previously scored 0/4 were replayed byte for
byte through the class digital transport, live Deepgram, the project Pi
foreground on OpenRouter, a real local Pi worker and local BMO Piper.
The local controller committed each request once. The worker saved a three-step
checklist under sixty words. The arithmetic reply was “12” with zero tool
calls. The status tool returned the original job ID at revision one, completed.
All five checks passed, including a reply playback receipt for each turn and
the saved draft. This is a digital transport run on a Mac.

| Turn | Time from local VAD end to the first task-specific speaker callback |
| --- | --- |
| Draft accepted, “On it.” | 3.427 s |
| Arithmetic answer | 2.430 s |
| Completed checklist status | 4.096 s |

The earlier acoustic classifier could hold a finished request until timeout.
Forcing Deepgram to finalize at the first quiet frame could also lose a
sentence-ending marker. An intermediate repair submitted a second job from a
trailing qualifier. The controller now preserves short sentence gaps, considers
settled words and provider endpoint timing, and checks the final before dispatch.
The installed Mac suite passed 489 Python tests and 98 JavaScript tests with
zero skips. The versioned Python subset passed 459 tests. The duplex control
simulation and compile checks passed. Physical microphone timing and Raspberry
Pi performance require separate measurements.

## Consolidated side-chat integration

A live three-prompt typed Pi smoke test submitted one draft, answered the
unrelated arithmetic turn without tools and retrieved the same job.
Two digital runs disconnected during playback. The upstream rig suppressed
a missing SciPy import during 24-to-16 kHz resampling. With the benchmark
dependency installed, all three recordings completed. The floor controller
discarded two unfinished turns, the remaining status query found no delegated
job, and the run passed zero of four spoken-routing checks. The control simulation
preserved a running job across speech interruption. Physical microphone timing
and Raspberry Pi qualification remain open.

## November 21 · Project-local Pi portfolio research and export

A typed Mac Pi replay of “make me a portfolio website and look up my work” invoked the separate research worker. Its only tool was the pinned pi-web-search Brave search. The first personal query included several work-related keywords and returned no usable evidence. A fresh run using the approved public name returned three sourced candidates. The operator selected two. The local website job created a ZIP containing those two facts, their links, the stylesheet and a GitHub Pages marker. The archive passed CRC and file-hash checks. Isolated Chromium loaded the export under a repository subpath at 1280 × 800 and 390 × 844 with external requests blocked. Both sizes showed the selected facts without horizontal overflow or page errors. The run exercised live OpenRouter and Brave, the Pi extension, fact selection, the supervisor and static export. Microphone capture and GitHub deployment were outside this replay.

The installed Mac Python suite passed 314 tests, including 284 versioned tests. All 71 JavaScript tests passed. Both suites had zero skips. The duplex control demo and Python compile check also passed.

## November 21 · Fresh verification after a spoken correction

The Sri Lanka microphone trace recorded six lookup tool attempts and zero Brave responses. The foreground inserted a year the speaker had not supplied. The local resolver repeatedly asked the speaker to confirm that guess. On the next turn BMO answered from memory.

In a fresh, isolated Mac Pi session, replaying the two committed transcripts as text produced two live Brave Web receipts, five sources each. Neither turn explicitly asked for search. The second query used the public question from the first receipt and requested recent developments. The final reply was “I checked again, but I couldn’t confirm that from the sources I found.” An intermediate build had claimed that no newer event occurred. The final version accepts a complete source sentence for that kind of recheck or reports the uncertainty. This test covered the Pi foreground, OpenRouter and Brave Web. Microphone capture, physical playback and Brave Answers were outside this replay.

Installed Mac verification passed 313 Python tests including 283 versioned tests, plus 65 JavaScript tests, with zero skips. The duplex control simulation and Python compile check passed.

## November 20 · GitHub, streaming prototypes and Brave in main Pi

**GitHub.** The installed main launcher loaded the bundled `me3-github` skill. With the microphone closed, the configured Luna model called the GitHub tool and a Pi RPC client approved a clone of the public CopilotKit/OpenIntelligentUI repository into a disposable chat folder. GitHub CLI authentication was available. Ten local GitHub tests covered the five operations, approval, cancellation, expired authority, and branch handling. Commit, push and pull used disposable Git repositories. Pages create/update used a simulated GitHub API response. The verification made no remote writes.

**Streaming prototype.** The installed renderer uses partial HTML and CSS processing from CopilotKit/OpenIntelligentUI revision `8391a94c1c3939c679e40ddd7bfc08a9ef690e70`. A real Luna turn emitted 854 tool-call deltas. Chromium observed 40 distinct preview revisions before the save, operated the final checkbox and requested only loopback resources. The final 2,931-character HTML matched the file saved into the Pi chat. Seven prototype tests included stale calls across turns and closure of the preview.

**Brave.** With the key unset, the real Pi launcher routed a public fact, news, and a research request to the missing-credential response automatically. The local host was then exercised with simulated HTTP responses and dummy per-plan keys. It displayed a brief generated answer with links, returned web findings for research and news, left a private file question local, and cancelled an outstanding lookup on detach. A private terminal prompt was checked for hidden key entry and preservation of unrelated settings. Live Brave responses and account entitlements remain unverified by operator choice.

**Regression evidence.** The installed Python suite passed 365/365, the v1 subset passed 335/335, and Node passed 25/25. All three had zero skips. The control simulator and compilation passed. This run kept the physical microphone closed. Acoustic and Raspberry Pi qualification are recorded separately below.

## November 20 · Main Pi chat work folders and full-duplex status

With the installed main Pi launcher, a live Luna turn created a requested text file in a disposable store. The terminal read back a saved file, opened a distinct empty folder on a new chat, then reopened the original folder after resuming that chat. The startup status now waits for a microphone frame after the output transport opens. Three seconds without input frames produces a stall warning. The mode tests exercise late frames, recovery and pause.

**Mac device check.** The main local transport opened the physical microphone and output device. During one second of generated low-volume tone playback the terminal received seven microphone level events before the output completion receipt. This check discarded microphone audio locally, used fixture inference and closed both devices. It measures simultaneous device I/O. Physical speech recognition, acoustic echo cancellation and human interruption latency still need separate measurements.

**Synthetic interruption through the speech providers.** A digital input interrupted a spoken file reading. Whisper shortened “What are my files here?” to “my files here.” The initial run timed out waiting for a listing. After adding the short inventory request, the identical input interrupted Kokoro, produced the shortened commit and received the file listing through the output transport. The test used a temporary authenticated loopback Whisper service, client Kokoro and the local MCP path. The operator-configured private-network Whisper address failed a separate connection check. The physical microphone stayed closed during this test.

**Regression checks.** The installed full suite passed 356/356, the v1 suite passed 326/326 and the terminal tests passed 8/8, all with zero skips. The control simulation and compilation passed. Dataset scoring and Raspberry Pi hardware validation were outside this run.

## November 20 · Conversation, delegation and two-session recall

The Mac terminal profile now uses a fresh conversation store with owner-scoped memory enabled. Existing installations can opt in with `ME3_MEMORY_ENABLED=1`. A voice turn and an explicit recall command can retrieve the current conversation and the two most recently closed sessions with recorded conversation for that owner. A SQLite regression exercises a third older session, an overlapping session, a second owner, a long current conversation and an explicitly saved note.

**Live model checks.** With a disposable store and simulated playback receipts, Luna answered “What are my files here?” by asking the speaker to share a document. The host recorded zero jobs. A subsequent desk-layout checklist request created one job, which the configured Sol worker completed. In a separate check, three closed sessions contained synthetic color choices. Luna named both choices from the last two sessions and created zero jobs.

**Speech check.** The configured private-network Whisper endpoint was offline. A temporary loopback service on the same Mac transcribed one client Kokoro sample exactly. Time to first PCM was 2.80 s cold and 2.35 s warm. The first ASR request took 8.08 s with server prewarming disabled. These component measurements used closed audio devices. Physical capture, VAD-end-to-audible latency, dataset scoring and Raspberry Pi validation were outside this run. Normal owner-verified startup still requires a wake phrase and speaker verifier.

**Regression checks.** The installed full Python suite passed 352/352 and the v1 suite passed 322/322. All seven terminal widget and voice-mode tests passed. All three runs had zero skips. The duplex control simulation and Python compilation passed.

## November 19 · Microphone feedback in Pi

The row below the Pi input shows the peak level of live 16 kHz microphone frames before echo processing and VAD. The client sends a scalar peak at most eight times per second. The latest accepted ASR partial appears alongside the meter until the turn finalizes or is consumed as a backchannel. The Mac trusted-room demo showed a −34 dBFS reading from its physical input. A Pipecat regression checked the peak of an injected PCM frame during a paused reply, and the widget regression exercised partial replacement, commit and closure. A subsequent count in that physical session showed eight provisional ASR revisions and seven commits. Transcript accuracy was not scored. The installed full and v1 Python suites passed 351/351 and 321/321. All seven Pi mode/widget tests passed, with zero skips across the suites. The duplex simulator and compile checks passed.

## Mac bootstrap

`python3 start.py` now installs the client, prompts for optional credentials and opens the native Pi terminal. A Mac terminal run with a disposable config entered one replacement secret, skipped six prompts and opened Pi. The terminal capture contained no secret, and sourcing the resulting file returned both the replacement and the previously saved key. In an isolated checkout with Pi absent from PATH, the real npm installer produced project-local Pi.dev 0.84.2. The Mac already had the Kokoro bundle; setup verified its pinned assets. This run used the cached Pipecat wheel after a GitHub connection timeout. A fresh model download and a clean MLX server installation were not part of this run.

The installed v1 suite passed 321/321, the full Python suite passed 351/351 and the Pi mode/widget tests passed 6/6. All had zero skips. The duplex simulator and compile checks passed.

## November 19 · Voice-first mode in the native terminal

Opening the interactive ME3 launcher attaches the local duplex audio pipeline. The default profile requires wake and speaker verification. The Mac **ME3 Voice Demo.command** launcher selects the trusted-room profile explicitly. Entering `/me3 duplex` or pressing F6 releases the microphone and speaker. Repeating the toggle opens a fresh audio session in the selected profile. Typed input and the worker widget remain available. Replacing the Pi chat pauses voice until the operator resumes it.

A Mac pseudo-terminal opened the actual demo launcher with digital microphone and speaker ports. Before any keystrokes, a synthesized request asked Pi to delegate a six-item neighborhood stargazing checklist. Whisper recognized the request, a Pi.dev worker took revision 1, and a second spoken turn interrupted the acknowledgment during Kokoro output. The worker completed the checklist 3.62 seconds after barge-in. The test pressed F6 to pause and F6 again to resume. A repeat completed the same scenario with a fresh job and exited through Ctrl+D. A separate owner-gated startup test used temporary verifier settings and silent digital ports. It initialized the Mac PyAudio handle, paused and exited cleanly. A separate native-terminal check typed `/me3 duplex` three times on silent digital audio ports and observed pause, resume in the same ownership profile, then pause. A lifecycle regression also checks that failed startup releases the audio device handle. This is software transport evidence. Physical audio timing and real verifier enrollment remain open.

The installed Python v1 suite passed 317/317, the full Python suite passed 347/347 and the native mode/widget tests passed 6/6, all with zero skips. The duplex simulator and compile checks passed.

## November 19 · Live Pipecat transcript in the Pi terminal

The native Pi voice widget receives session-scoped events from the duplex controller. It revises the current Whisper hypothesis in place and shows the exact foreground clause submitted to Kokoro. Audio start and completion use the Pipecat output transport. A partial transcript only updates the display. The regular microphone path applies the existing ownership checks before publishing a transcript.

Two Mac runs started the native extension through Pi RPC, issued `/me3 voice demo`, substituted digital 16 kHz input and a 24 kHz output sink for the hardware devices, and read the actual Pi widget updates. Both used the configured Whisper endpoint, Luna and local Kokoro through the existing voice runtime. Each injected the correction when the sink received non-silent audio from the first answer.

| Pi widget observation | First run | Repeat |
| --- | --- | --- |
| Distinct provisional ASR lines across both turns | 4 | 3 |
| Committed transcripts | 2 | 2 |
| Rainbow explanation interrupted during output | 1 | 1 |
| Completed spoken correction | “2 plus 3 equals 5.” | “2 plus 3 is 5.” |
| Corrected reply at software sink (PCM16 bytes) | 100,080 | 84,892 |

On the repeat, the corrected turn took 1.82 s from its last VAD stop to committed ASR and 2.23 s more to submission of the reply for synthesis. The host requested foreground cancellation at barge-in. The test did not measure physical speaker stop, acoustic echo or remote provider cancellation time. A separate Pipecat regression kept a delegated fixture job running through a paused reply and a recognized backchannel. The first two digital runs had no active worker job.

A third run queued a real stargazing checklist through the native Pi terminal during synthesis. Job `4b7137eb87804b7f819e2d5989c9a5ad` was running at barge-in. Pi marked the first clause interrupted, then showed “Five.” receiving a 34,716-byte transport receipt. The worker widget displayed its draft. Revision 1 completed 18.29 s after barge-in with a 1,321-byte Markdown checklist in the isolated test state.

The installed Python v1 suite passed 316/316 and the full suite passed 346/346. Both Pi widget tests passed, with zero skips across these checks. The duplex control demo and compile checks passed.

## November 19 · Native Pi.dev terminal

The operator launcher now opens a Pi package with Luna and a single allowlisted ME3 routing tool. The browser listener was stopped. On the Mac, the extension listed the previous owner’s saved jobs and Luna delegated through the native tool to Sol. In a separate run the foreground Pi session was replaced after submitting job `990fdf31527048b1af35734038e3f941`. The same revision completed and the new chat retrieved the 885-character star-chart guide.

The terminal demo voice pipeline received digital 16 kHz microphone input. All three local MCP clients initialized, Whisper returned the arithmetic question, and local Kokoro delivered 84,776 bytes of mono PCM16 to the 24 kHz software sink. The final transcript misheard part of the follow-up instruction. This test used software audio ports. Physical microphone permissions, acoustic interruption timing and hardware owner verification remain open.


## November 19 · Delegated worker console

The local demo serves a read-only console at `/workers`. It follows the active job or pins a particular job and revision. Visible Pi.dev output is retained separately from debug events (up to 65,536 characters for each of the last 20 streamed revisions). A completed job whose stream is no longer in memory displays its saved result. Direct workers without a streaming callback display the saved result on completion.

On the Mac, Chromium submitted a meteor-watching field guide through the main client. The console showed 35 distinct output lengths while the actual Pi.dev job was running, then displayed all 982 characters. Reloading the pinned revision reproduced that text, the voice connection kept the same client ID, and the console fit a 390-pixel viewport.

## November 19 · Luna conversation on the Mac

The foreground is `openai-codex/gpt-6-luna` through Pi.dev. Four live Pi requests reported that exact model and outbound reasoning effort `none` in the pre-request hook. Luna answered a spoken-style arithmetic question, proposed a printable checklist job, selected public lookup for an officeholder, and acknowledged a conversational cue. The Mac has no configured Brave key for live retrieval.

In the browser, synthesized microphone input asked for arithmetic and a cycling-club invitation. Luna answered “Half of 80 is 40” and proposed delegation. The independent Sol worker saved a one-sentence invitation. Kokoro read it aloud and Chromium confirmed the complete report. The first ASR final rendered “Answer” as “Sir” in the arithmetic question. [Recorded Mac events](evidence/2026-11-19/luna-voice.json)

## November 19 · Turn detection on the Mac

The Mac demo uses Silero for speech activity and Pipecat Smart Turn v3 for end-of-turn evidence. The controller combines that evidence with the final Whisper transcript before handling a request. The OpenJev model and its standalone benchmark profile were removed from the Mac. The [November 18 benchmark record](evidence/2026-11-18/mac-class/README.md) retains the original model identity and results.

After removal, the bundled Smart Turn v3.2 CPU model ran offline on the Mac and classified both saved speech clips as complete. It also classified the first second of one five-second clip as complete when that prefix was presented in isolation. This probe measures the acoustic classifier alone. Nine capture regressions passed, including holding an incomplete turn and discarding a stale final after speech resumed.

## November 19 · Integrated course MCP launcher, Mac acceptance

`./scripts/me3.sh course` launches a trusted local browser harness and three MCP servers on the client. The Mac demo used authenticated server Whisper, local CPU Kokoro, and separately configured Pi.dev foreground and worker processes. The browser microphone received synthesized speech. The submitted gardening brief produced a one-page site with a seasonal calendar, four working watering checkboxes and container guidance. The host verified the original revision at desktop and mobile widths and served it on loopback through the task MCP preview operation. [Recorded events and stage clocks](evidence/2026-11-19/course-mac.json) · [Verified HTML](evidence/2026-11-19/rooftop-garden.html)

| Event in the successful run | Observed result |
| --- | --- |
| Spoken delegation | ASR MCP returned the brief. Task MCP submitted job `5fed51921f3a41fa9787077abd8301fd`, revision 1. |
| Barge-in during the explanation of rain | Chromium observed the old audio source stop 234 ms after the injected clip started. The host recorded closure of the old foreground stream 9 ms after its barge-in event. Both are software observations. |
| New spoken turn | The correction asked for two plus three. Local Kokoro spoke “5” and Chromium confirmed playback. VAD end to first PCM took 6.459 s. |
| Independent work | The same revision completed 85.062 s after barge-in. The task MCP server returned the saved result and started its verified preview. |

An earlier attempt lost the opening word of the request. Browser pre-roll now retains 750 ms. One site attempt exceeded the Pi protocol byte budget; framing and generated content now have separate bounds. A later page failed its offline browser check because of a blocked data-URL stylesheet. The successful brief requested one compact HTML file. The isolated verifier remained active throughout. The installed v1 and full suites passed 309/309 and 339/339 respectively with zero skips. The duplex simulator and compilation passed. Physical Pi installation, acoustic stop timing, p95 and sustained performance still require the board.

## November 19 · Duplex repair and class specification check

The previous browser trace contained five committed “Thank you.” turns followed by “You’re welcome!” Four microphone captures included only 0.96–1.09 s between start and stop, including the 0.9 s silence timer. The source audio was not retained. The continuous client now streams 32 ms microphone frames while the speaker runs, uses Silero before sending audio to Whisper, and provisionally suspends Web Audio on speech onset. RollingCapture runs final recognition and SmartTurn concurrently. A backchannel resumes existing audio, a committed correction invalidates it, and an incomplete turn has a two-second continuation window after analysis.

A Mac Chromium probe injected noise bursts, a rain question, “yeah” and a correction asking for two plus three. Noise triggered zero Whisper requests. “Yeah” paused and resumed the same playing utterance. The correction interrupted it and the new answer “Two plus three is five” received a playback receipt. One injected-clip start to observed Web Audio suspension took 304 ms. VAD end to first PCM took 10.172 s for the initial rain answer and 7.428 s for the correction. These are two software timings, measured before the speaker. Interactive response latency and physical barge-in remain open.

**Class specification**. The current Pipecat and browser paths use ConfiguredSpeech directly. The repository’s earlier stdio prototype has real MCP speech and task servers and a speech MCP client. The prototype speech launcher requires both HTTP inference URLs, while the current deployment selects local Kokoro by default. No recorded run combines the current duplex controller, Pi-hosted speech and task MCP calls, and a physical Pi 4/5 microphone and speaker. The slides also call for cancelling the LLM stream on speech onset. The current product pauses playback on onset and waits for turn classification before cancelling the foreground. The class performance table still needs Pi monotonic timestamps, denominators, mean and p95 for VAD-end to speaker, final ASR, first LLM token, first TTS audio and actual barge-in stop. [MCP implementation](../me3/mcp_server.py) · [Pi qualification](RASPBERRY_PI_TESTING.md) · [Class run](evidence/2026-11-18/mac-class/README.md)

## November 19 · Browser microphone to spoken conversation

A Chromium microphone played “What is half of eighty? Answer in one short sentence.” One click started the conversation. Server Whisper emitted two interim revisions and the final text. Local SmartTurn accepted it, the controller sent it to the independently configured Pi.dev foreground, and client Kokoro voiced “Half of 80 is 40.” Chromium received 84,974 bytes of mono PCM16 at 24 kHz, confirmed playback, and returned to listening. Ending the call released the microphone.

In this warm turn the host measured 1,178 ms from microphone stop to final transcript and 3,951 ms from submission to first PCM. An earlier cold turn took 6,221 ms and 6,189 ms respectively. This is single-Mac digital microphone and browser playback evidence. Physical playback, speaker verification, extended memory stability and Pi-device latency remain unmeasured here. The demo ran without a local language model and with speech-server prewarming disabled.

The installed v1 suite passed 306/306 and the full suite passed 336/336, with zero skips. The duplex control simulation and compilation passed.

## November 18 · Spoken task to saved result

`./scripts/me3.sh web` launches the browser client from the package. The earlier inspector could display a saved artifact. **Speak result** now requests its current revision through the controller and records delivery only after browser playback. **Delegate task** accepts the operator’s own brief. **Send when I stop** can submit the final Whisper transcript. The UI identifies Qwen as the conversation model and local Kokoro as TTS.

| Real Mac browser run | Worker artifact spoken by Kokoro | Evidence |
| --- | --- | --- |
| Suggest one short name for a bookstore on the moon | Lunar Leaves | Browser reported the end of playback and the stored report state reached confirmed. |
| Convert three hours into minutes | Three hours is 180 minutes. | Same path with a different request. Final Whisper text arrived 1.13 s after microphone stop. Speak result to first PCM took 2.26 s in this turn. |

Both probes fed synthesized speech to Chromium’s microphone and used the configured authenticated Whisper, local Pi.dev worker and local Kokoro. They establish digital delivery through the browser. Qwen returned connection errors on three attempted paraphrase probes, so foreground language understanding and first-token latency have no live result in this run. Single-request text/action streaming, ambiguity, retained task context and suppression after restart were exercised through controlled tests. The wheel includes the browser interface and the client reads the operator’s existing configuration.

## November 18 · Live browser UAT on the Mac

The temporary, Git-ignored inspector runs on client loopback. Its microphone submits rolling 16 kHz audio to Whisper and places the final transcript in an editable field. **Send** commits the turn. Word boxes are grouped by the revision in which they appeared. The clock measures host events and browser playback receipts. New browser and scenario runs retain no audio files.

| Probe | Observed outcome |
| --- | --- |
| Chromium microphone and speech | A synthetic microphone produced provisional and final Whisper transcripts. Sending `/jobs` produced local Kokoro PCM and a browser playback-end receipt. One sample measured 2,156 ms from microphone stop to final transcript and 2,877 ms from Send to first PCM. |
| Configured foreground inference | An ordinary conversational turn reached the configured Qwen route and raised a provider error. The client surfaced the failure and submitted the availability message to TTS. |
| Configured delegated inference | A real local Pi.dev worker produced 30 visible text updates for a four-line poem, reached completion, and returned a readable artifact in the browser. |
| Private owner memory | In disposable owner storage, a newly saved fact survived a browser reload. Pausing memory hid the entries. |
| Pipecat scenario with synthetic user speech | Backchannel and redirection passed 5/5 checks. Corrected delegation and checkpoint return passed 2/2. Both runs exercised the real speech models and controller with scripted foreground and worker replies. Both emitted the spoken text and PCM events. |
| Installed regression suites | 299/299 v1 tests and 329/329 full tests passed, zero skips. The duplex control demo and compile checks passed. |

These probes used a Mac and digital audio. Physical microphone overlap, owner verification, Raspberry Pi performance and the class benchmark have independent qualification records below.

## November 18 · Operator-selected roles and fresh Mac acceptance

The default speech path uses authenticated server Whisper and client Kokoro. Operators can select Qwen, an OpenAI-compatible endpoint, OpenRouter, or local Pi.dev independently for conversation and delegated work. Set these in the client’s private `.env`; the speech server has its own `.env.speech-server`. The November 18 Mac run used a separate foreground profile. [Role matrix](SETUP.md#choose-the-two-llm-roles) · [Class run command](BENCHMARK.md#run-the-class-benchmark-with-the-selected-client-configuration)

- **Installed verification.** The final v1 suite passed **298/298** in 44.621 s. The full suite passed **328/328** in 45.952 s. Both had zero skips. The duplex control demo and compile checks passed. [Verification receipt](evidence/2026-11-18/acceptance-verification.json)
- **Class direct feed.** On an M2 Mac with 16 GiB, one complete round and three stage phrases yielded 17 recording variants from 13/13 completed queue items. The assistant missed all three timed replies. All four v1.5 main trials missed the opening reply, so the harness could not inject their overlap. The scorer recorded one 188 ms software stop and no follow-up on that interruption. There was no judge. An earlier run exposed duplicate final ASR requests from repeated VAD stops; the corrected run completed all clips. [Class results and full denominators](evidence/2026-11-18/mac-class/README.md)
- **Generated speech to controller.** With real speech inference and instrumented foreground/worker fixtures, one “Yeah” scenario passed 5/5 checks, including resuming the same reply, redirecting to snow and keeping the worker alive. One disfluent delegation and “go back” scenario passed 2/2 checks. Of three “Mm-hmm” sessions, one had an eligible overlap and zero resumed it. Both post-fix sessions missed the overlap prerequisite. These are digital, single-host measurements with owner verification bypassed. [Five individual receipts](evidence/2026-11-18/README.md#supplemental-spoken-routing-on-the-mac)
- **Normal voice.** In the existing private client profile, doctor identified an empty wake phrase and a missing authenticated verifier. The selected Qwen endpoint refused a live probe. Live OpenRouter and Brave validation requires operator credentials. Physical audio, the 250 ms p95 gate and the 30-minute Pi soak remain open.

## November 18 · Earlier two-host deployment handoff

Whisper stays on the authenticated speech server. The client now defaults to pinned CPU Kokoro ONNX and can explicitly select server Kokoro through the same playback scheduler. Normal voice uses a client-loopback verifier. The client owns the OpenRouter foreground adapter, local Pi worker, Brave lookup, private profile, browser verification, durable revisions and report receipts. [Implementation decisions](ARCHITECTURE_REVIEW.md) · [Setup](DEPLOYMENT_2026-11-18.md)

- **Installed checkout.** The full suite passed **306/306 with zero skips**. The separate v1 run passed **276/276 with zero skips**. The duplex control demo and Python compilation passed. On macOS, 50 repeated pairs of signal and explicit stop checks passed after fixing an intermittent benchmark-wrapper shutdown race. [Verification report and source hashes](evidence/2026-11-18/verification.json)
- **Real speech models, Mac loopback.** Both routes produced PCM that Whisper transcribed exactly, one synthetic sentence each. In the paired run, warm first PCM / generation RTF were **4.659 s / 2.215** for client Kokoro and **0.456 s / 0.209** for server Kokoro. The client has yet to demonstrate sustained RTF below 1. [Timing and raw evidence](evidence/2026-11-18/README.md)
- **Provider and tool coverage.** The installed Pi CLI sent the pinned worker settings to a local HTTP fixture. Brave citation and failure behavior used HTTP fixtures. Website checks launched real desktop/mobile Chromium viewport contexts against generated fixture bundles, including rejection of broken navigation, overflow, missing content and disallowed networking. [Routing receipt](evidence/2026-11-18/openrouter.json)
- **Open gates.** The configured LAN connection failed. OpenRouter credentials, Brave credentials, a configured client verifier, and a reachable Pi target were unavailable. At that checkpoint the aligned course profile had zero fresh recordings. The later APUS profile is reported above. Physical ownership, acoustic stop timing, target load and soak still require deployment measurements.


## November 17: checkout refresh and architecture review workflow

Local `main` was fast-forwarded from `2dc3554` to `edae1a1`, bringing in the
owner-scoped text memory, explicit Pi foreground profile and Linux launcher
selection. `hermes/conversation-return-v1` remains at `d19bbd7`; it was not
merged or promoted. Its separate benchmark failures remain on that branch.

[ARCHITECTURE_REVIEW](ARCHITECTURE_REVIEW.md) is the shared Markdown/Mermaid
review surface, linked from README and AGENTS. It maps current runtime/inference
responsibilities, completion/delivery/focus and memory boundaries. The user
comments on architecture and decisions in chat; the agent maintains proposals,
implementation and verification. The initial product decisions remain open.

Initial v1 verification ran **211 tests, with three failing subcases** of the
Pi launcher-routing test on macOS. The test used the real host `uname` while
expecting Linux selection. A focused rerun reproduced all three failures.
The fixture now explicitly selects Linux or Darwin and provides both runtime
environments so wrong-platform selection is observable. The three launcher tests
then passed in 2.204s. No launcher or other runtime behavior was changed here.

Final verification in the installed Mac `.venv313` checkout:

- **211/211 v1 tests**, zero failures/skips, 15.151s.
- **241/241 full-suite tests**, zero failures/skips, 15.550s.
- `python -m me3.duplex_demo`, compilation of `me3`, `tests` and `integrations`,
  and `git diff --check` passed. Final suite logs contain no ResourceWarning or
  RuntimeWarning matches.

An earlier full-suite run completed 241 tests with **one failure**, in
`test_term_and_explicit_stop_reap_owned_child` (`signal=True`). A separate
repeat reproduced wrapper exit 1 with `[Errno 1] Operation not permitted` on its
fourth attempt; a temporary diagnostic copy subsequently passed ten attempts.
The final full-suite repeat passed without changing benchmark code/tests.
The permission failure's cause remains unconfirmed; it is not claimed fixed.
The failed suite, reproduction, diagnostics and passing logs are retained
locally under ignored `.local/architecture-review-20261117/`.

These are source documentation, control/SQLite/static-build tests, fixture
inference, local transport checks and a control simulator. No provider smoke,
dataset scoring, acoustic capture or target-hardware validation was run for
this update. Existing live-voice and hardware acceptance gates remain open.

## November 15: lightweight owner-scoped text memory

Added opt-in runtime memory, separate from the coding assistant's Pi memory.
`ME3_MEMORY_ENABLED=1` uses a private mode-0600 SQLite file under the existing
state directory, with no new dependencies, embedding service or third model.
This checkout's ignored `.env` enables it for the next normal launch; provider,
speech, account and ownership settings were not changed. No personal facts or
old coding-agent conversations were imported.

Accepted committed owner turns and software-receipt-confirmed assistant clauses
are retained across session end/restart. Partial/stale/unverified input and
unknown/cancelled playback are excluded. Facts/projects require explicit owner
commands; the model cannot write its own beliefs into memory. Retrieval is
bounded keyword/recency data, not instructions, action approval or job truth.
Foreground context includes live owner-filtered task status; workers receive
only relevant saved notes, not the conversation archive. Static website
validation and job revisions remain unchanged.

Per-owner bounds are 64 notes, 32 sessions and 256 messages, with 4,000-character
message excerpts. Foreground/worker memory context caps are 7,500/2,500 JSON
characters. `/memory`, `/remember`, `/project`, `/recall`, `/forget` and
`/memory on`/`off`/`clear` expose inspection, correction and privacy controls.
Forgetting also removes literal repetitions and fences that owner's active
foreground context, without cancelling jobs. Whole-memory deletion pauses
retention but does not erase job artifacts, harness sessions, backups or text
already sent to a provider. Course and explicitly opted-out sessions neither
use memory nor receive memory-change interruptions.

RED tests preceded implementation and reproduced storage-error misreporting,
opted-out-session interference, failed-startup lock leakage, shutdown blocking
and persistence failures undoing playback receipts. Those regressions are fixed.
Final verification in the installed `.venv-pi` checkout:

- **20/20 memory tests**, zero failures/skips, 0.289s.
- **211/211 v1 tests**, zero failures/skips, 14.324s.
- **241/241 full-suite tests**, zero failures/skips, 16.484s.
- Final test logs contain no unclosed-resource or unawaited-coroutine warnings;
  memory tests explicitly enable ResourceWarning reporting.
- `python -m me3.duplex_demo` and compilation of `me3`, `tests` and
  `integrations` passed; `git diff --check` passed separately.

These are local SQLite/control tests, fixture inference, actual static syntax
checks and a Pipecat in-process transport regression. No successful live
provider call, microphone test, acoustic latency/AEC measurement, new benchmark
score or target-hardware qualification is claimed. Existing speech auth and
normal ownership prerequisites remain unresolved here. Details and deletion
limits are in [MEMORY.md](MEMORY.md); earlier implementation evidence follows.

## November 7: explicit Pi-fast foreground demo profile

At operator request, `ME3_FOREGROUND_PROFILE=pi-fast` now selects a separate
local Pi agent for conversational inference instead of Qwen/Nemotron. Worker
jobs retain their independent Pi sessions. Mic/speaker and orchestration remain
on the Pi; Mac ASR/TTS settings are unchanged. This is an explicit alternative
to the November 4 foreground selection, not a fallback or third LLM role.

The warm foreground subprocess has tools/resources disabled, an in-memory
session and independent cancellation. Each turn resets context, checks the exact
provider/model, requests thinking `off`, checks supported levels and effective
state, then streams text deltas. Reasoning/tool events, mismatched final text,
provider errors, unsettled/aborted runs, deadlines and early stream closure fail
explicitly and reap only that foreground child. Runtime shutdown closes it.
No realtime/provider latency guarantee follows from these settings.

RED fixtures preceded implementation. Final installed verification: **191/191 v1
and 221/221 full tests**, zero failures/skips; simulator and compilation passed.
Ten new foreground tests use subprocess fixtures, not real inference. Additional
fixture variants initially failed due to incorrect test-string substitutions;
those fixtures were corrected and rerun. Final runs have no resource warnings.
The earlier 218-test run predates the three additional failure-path regressions.

Ignored `.env` explicitly selects `pi-fast`, `openai-codex/gpt-6.1-sol` for the
foreground and is mode 0600. Real inference was attempted twice but rejected for
missing credentials in the isolated `.local/pi` auth store. Protocol preparation
accepted and reported thinking off before the prompt; no actual successful model
response or inference latency is claimed. The unrelated default Pi login was
not copied, reinterpreted or substituted. Mac speech auth and normal ownership
settings remain blocked as recorded below. No demo server has been left running.
See [setup](SETUP.md#explicit-pi-only-llm-demo-profile-november-7).

## November 7: Raspberry Pi local launcher check

`scripts/me3.sh` now selects the installed `.venv-pi` on Linux for doctor,
console and local microphone/speaker voice mode; the separate Mac speech
interpreter is unchanged. Plain `.env` assignments are exported to children.
Pi worker orchestration and the fast Qwen foreground controller remain local;
only configured inference requests leave the host.

Launcher regressions first reproduced missing Mac interpreter failures for all
three Pi modes. Installed verification after the fix: **181/181 v1 tests** and
**211/211 full-suite tests**, zero failures/skips. These include three launcher
fixture tests, not provider or acoustic tests. Control simulator and compilation
also passed. Logs are local under `.local/demo-check/`.

Live launch was attempted and exited explicitly with missing foreground
BASE_URL/model configuration; no runtime was left running. The Qwen profile is
selected but endpoint/model/key are empty. The configured Mac speech listener
at port 8002 was reachable but returned HTTP 401 with the configured ASR token.
Wake phrase and independent speaker-verifier settings are also absent. No live
voice, speech inference, physical AEC or end-to-end hardware acceptance is
claimed by these checks.

## November 7: published Turbo-constrained build and canonical ME3 validation

The published branch is `main`, including `hermes/benchmark-latency-v1` and its
committed evidence without rewriting that history. The final measured build
is `6bbbfd57d5e5c062ec3846762158118a7318b0db`; subsequent evidence/documentation
commits retain its runtime code. Pi.dev remains the default local worker and the
controller remains harness-neutral. The operator's exact Whisper Turbo constraint
is retained: `mlx-community/whisper-large-v3-turbo`. Qwen, Kokoro/`af_heart`,
credentials, billing configuration and the external scorer were not substituted.

The unchanged canonical ME3 benchmark `57eaddbc188ce9a19b8fd002b575f703426956f4`
with the complete official dataset ran seed 231, ten phrases x three runs and
three complete duplex rounds. Run `2026-11-07_06-10-46` completed **60/60 queue
items / 72 recordings**, zero transport/scoring errors, in **1357.089s**.
Every recording, including clean twins, received a fresh local runtime through
the official assistant/reset hooks. The global course ownership bypass is
explicit. No custom subset, development prompt pilot or simulator is used as
benchmark acceptance evidence.

| Metric | Mean | p95 | ME3 target | n | Observation |
| --- | --- | --- | --- | --- | --- |
| E2E, VAD end to output mark | 2.552s | 3.711s | 4s | 29 | Below on observed samples |
| ASR final | 1.470s | 2.036s | 0.8s | 30 | Over |
| LLM first text | 0.402s | 0.745s | 1.5s | 29 | Below on observed samples |
| TTS first PCM | 0.424s | 0.696s | 0.6s | 29 | Over |
| Interruption stop | 0.337s | 0.406s | 0.8s | 3 | Below on observed samples; n=3 is insufficient |
| Corpus WER | 3/207 = 1.449% | Not applicable | 15% | 30 | Below |

There were **29/30 recorded phrase replies**. The scorer excludes missing stage
measurements; those exclusions are not passes. Recorded digital speech onset
mean/p95 was **3.066/4.158s** over 29 replies, distinct from the output-mark clock.
Six interruption cases were scheduled, but only three had valid stop timing;
already-silent cases are not assigned zero latency. The sampled stop result
does not establish a reliable p95 or the specification's 250ms acoustic gate.
The maximum E2E/LLM samples, 6.304s/4.609s, remain in the reports.

Behavior remains incomplete: turn-taking TOR **1/3**, interruption TOR **2/3**,
false-turn rate **2/6** under the scorer's word threshold, and no counted speech during
the three synthetic and three Candor pause windows. Four of six false-turn recordings contain detected bot speech, including short
replies below that threshold. That rate does not establish rejection of
non-addressed speech. Backchannel trials returned in **2/3** cases and one
stayed silent. The previously stalled first-round acknowledgement returned after
**1.832s** while remaining provisional; broader acknowledgement semantics remain
unqualified. Content relevance/Respond/Resume labels and UTMOS are unscored.

Implemented and tested increments:

- `a8dbd9c`: owner-only, instance/generation-fenced benchmark resets with bounded
  launcher group cleanup and fresh log/runtime directories. This explicit
  benchmark process reset is separate from ordinary voice-session lifetime.
- `fc3e0c1`: resolve entirely empty final recognition without a transcript or
  action; fence late empty results and deferred stops after resumed speech.
- `1271346`: reuse the selected Turbo decoder's full-context encoder features
  for confident automatic language detection. Below 0.95, use the original
  detector input without evicting decode features. The padding is a changed
  heuristic, not universal language/quality equivalence. Twenty native generated
  development pairs retained text/language/all word fields. Seventeen warm
  ordinary pairs averaged 1.824s -> 0.978s; ambiguous and cold observations are
  retained separately. No English default or smaller ASR was selected.
- `c5292c0`: preserve decimals, dates, versions, titles and source words across
  token partitions and bounded clause cuts; indivisible oversized tokens fail
  explicitly rather than emitting fragments.
- `c321634`: CPU-development VAD onset settings reduce quiet-speech delays while
  retaining SmartTurn, ownership and action gates. Synthetic development onset
  p95 was 393ms over 135 correlated variants; 66s of artificial negatives is
  insufficient speech/echo/false-interruption qualification.
- `cd9232f`: an ended, wholly affirmative acknowledgement can resume retained
  audio without semantic commitment, a new request, history entry, job approval,
  cancellation or epoch change. All earlier hypotheses can veto this relaxation.
  Transport-observed PCM, current delivery rights and question lifetime guards
  prevent startup, pending-answer and stale-result misclassification.
- `6bbbfd5`: publish the planned Raspberry Pi pull/setup/ME3 procedure and the
  verified Sol model example. Actual ARM installation/device tests remain unrun.

Final installed verification: **208 passed, zero failures, zero skips**, 14.958s;
the required v1 subset passed **178/178, zero skips**, 10.532s. Demo, compilation
and changed-Python lint pass separately. The new floor tests include five actual
Pipecat fixtures with fixture inference; they are control/transport evidence.
Actual native/HTTP speech passed **6/6** checks earlier on the same speech model
code. Current real Qwen and Sol inference plus local Pi RPC passed. Overall
normal-voice doctor readiness remains false because the wake phrase and an
independent speaker/overlap/addressee verifier are absent.

Small TTS scalar/voice-cache probes and a decoder compiler candidate were not
promoted: the latter had an 8.151s cold invocation and changed observed PRNG
continuation. Two real-Qwen short-sentence prompt pilots completed their protocol
but failed manual quality gates. The original foreground prompt and Kokoro
inference path are retained. These are rejected development experiments, not
alternative benchmark scores.

**Next unpassed acceptance gate:** ASR final mean/p95 <=0.8s while retaining
Turbo; current native ordinary inference is about 0.98s and final scheduling adds
queue delay. TTS p95 <=0.6s also remains open. Broader semantic endpointing,
acknowledgement/addressee handling, long turns, busy-worker speech, content/MOS,
physical acoustics/AEC, actual Raspberry Pi installation and the 30-minute soak
remain unpassed. Mac direct-feed results do not qualify those gates.

Evidence: [complete iteration archive](evidence/2026-11-07/realistic-targets/README.md),
[canonical ME3 results](BENCHMARK.md), [setup/launch](SETUP.md) and
[planned Raspberry Pi procedure](RASPBERRY_PI_TESTING.md). The earlier
continuous-session measurements below are preserved with their original scope.

## November 7: benchmark-driven inference improvements

On `hermes/benchmark-latency-v1`, commits `87c3336` and `03e1ff7` improve the
selected models' inference path. Exact Qwen/Whisper/Kokoro IDs, local speech
weights, voice, credentials and the external scorer are unchanged. Remote
Qwen weights are provider-managed; its exact response model ID is checked.
Pi remains the default
worker and the controller remains harness-neutral.

Native profiling found three ~0.9s Whisper encoder evaluations per request.
Decode and word alignment receive byte-identical mel inputs. Request-local
reuse removes that duplicate evaluation, preserves automatic language detection
and word timestamps, and releases input/features on every exit. Six paired
real GPU checks on generated development speech fell from 2.838s to 1.937s mean
(31.76%); transcripts, language and every word timing/probability were identical.
Capture also reuses recognition for identical full PCM in the same generation;
final commitment still requires SmartTurn approval. Changed audio, new
generations, invalidation and close fence/erase that memo.

The actual optimized run `2026-11-07_02-16-38`, frozen at `03e1ff7`, completed
40/40 queue items / 44 recordings in 797.847s, with zero transport/scoring
errors. Same benchmark `57eaddbc`, seed 231, 10 phrases x 3 runs plus one
duplex round, same global course bypass and six-second gaps:

| Metric | Baseline mean / p95 | Optimized mean / p95 | Target |
| --- | --- | --- | --- |
| E2E, VAD end to output mark | 5.422 / 6.788s | 3.639 / 5.077s | 4.0s |
| ASR final | 4.454 / 5.231s | 2.786 / 3.546s | 0.8s |
| LLM first text | 0.335 / 0.890s | 0.153 / 0.117s | 1.5s |
| TTS first audio | 0.422 / 1.013s | 0.471 / 1.122s | 0.6s |
| Barge-in stop, n=2 each | 0.380 / 0.380s | 0.748 / 1.022s | 0.8s |
| Corpus WER | 4/207 = 1.932% | 5/207 = 2.415% | 15% |

E2E mean improved 32.89%, ASR final mean 37.46%. All 30 phrase trials had
recorded replies, versus 28/30 before. Optimized software stages have n=30;
baseline E2E/LLM/TTS have n=29. Recorded speech onset mean/p95 improved from
5.836/6.982s to 4.151/5.524s. The extra WER edit occurred in the same career
phrase that varied across baseline repetitions; no benchmark-specific text
correction was added. Native output equality is separate from whole-pipeline
WER. Provider and host load were uncontrolled between runs; LLM/TTS code was
unchanged, so their variation is not attributed to encoder reuse.

Duplex results remain mixed: interruption TOR 0/1 -> 1/1; turn-taking TOR
1/1 -> 0/1 (a three-word acknowledgement did not count); false turns remain
2/2 and pause TOR remains 0/1 in each pause group. One backchannel trial stopped
without returning. A slow interruption's mapped trace suggests ~0.922s before
VAD start and ~0.130s from that mark to old output ending; this is one digital
case, not acoustic qualification or justification to tune on a held-out clip.
No judge/UTMOS score, physical acoustic p95, busy-worker or Pi claim is made.
The unchanged six-second-gap protocol still permits context/capture carry-over.

RED/GREEN tests preceded both changes; each stage passed the installed suite.
The final suite is **141 passed, zero failures, zero skips**, 4.475s. Actual
authenticated HTTP speech passed 6/6 checks, including word timestamps and
concurrent ASR/TTS. Independent read-only review found no remaining
Important/Critical findings in the changes. Evidence and unchanged official
reports are in [latency improvement evidence](evidence/2026-11-07/latency-improvement/README.md).
After task resumption the unchanged source passed **141/141 again, zero skips**,
4.622s; the local speech service was found stopped after the interruption,
then restarted and its exact-model catalog verified.

**Next unpassed gate:** ASR final <=0.8s, E2E p95 <=4s, TTS p95 <=0.6s and
reliable interruption p95 <=0.8s. Current native ASR still takes about 1.9s;
further streaming/compute work is required. Detector/addressee qualification,
fresh-session resets, long-turn stitching, meaningful response quality and
larger independent samples remain open, along with the spec's acoustic targets.

## November 7: real course benchmark completed; latency gate not passed

The unchanged external benchmark at `57eaddbc188ce9a19b8fd002b575f703426956f4`
ran actual Mac Whisper/Qwen/Kokoro inference on agent `1168478`. Seed 231,
10 phrases x 3 runs and one duplex round completed all 40 queue items in
807.262s: **44 recordings, zero transport errors and zero scoring errors**.
Real `faster-whisper/small` CPU-int8 evaluation and Praat voice features ran.
No microphone or physical speaker was opened. The older benchmark checkout
and all failed attempts are preserved; nine external score hashes match.

| Metric | Target | Mean | p95 | n | Upstream result |
| --- | --- | --- | --- | --- | --- |
| VAD end to output mark | 4.0s | 5.422s | 6.788s | 29 | Over |
| ASR final | 0.8s | 4.454s | 5.231s | 30 | Over |
| LLM first text | 1.5s | 0.335s | 0.890s | 29 | Met |
| TTS first audio | 0.6s | 0.422s | 1.013s | 29 | p95 over |
| Barge-in stop | 0.8s | 0.380s | 0.380s | 2 | Met on two samples |
| Corpus WER | 15% | 1.932% | Not applicable | 30 | Met |

Four edits / 207 reference words; two of 30 phrase trials had no recorded
reply. Missing stage timings are excluded by the scorer, not passes. Actual
recorded output speech onset was 5.836s mean / 6.982s p95 over 28 trials.
These software/direct-feed clocks are separate from physical acoustics.

The first full attempt crashed when a resumed turn filled the ASR queue behind
native inference. Regressions reproduced two orderings. Commits `9c1064e` and
`1168478` retire superseded queued finals/partials without cancelling the native
lock holder, freeing capacity prematurely or weakening duplicate-final overflow
protection. Both RED/GREEN traces are retained. The final actual run had no
disconnections. Independent read-only review found no remaining
Important/Critical issues in that fix. Commit `4ec8997` adds optional accepted
ASR and validated LLM stage marks; partial/stale text cannot become final marks.
Fresh installed full suite after the final run: **136 passed, 0 failures,
0 skips**, 4.190s. Demo, compilation and lint are checked separately.

**Remaining failures/limits:** false-turn speech occurred in 2/2 sampled
side-talk/TV trials; v1 interruption TOR was 0/1; backchannel/background return
gaps were 5.096s/6.020s. The course profile globally bypasses ownership and
treats committed speech as addressed. Default six-second gaps carried earlier
speech/incomplete capture into later trials; accumulated capture hit the 16s
cap once and was discarded. This is a diagnostic continuous-session baseline,
not independent per-clip ownership/turn qualification. Long dictation remains
unimplemented. No relevance or v1.5 content judge was configured; UTMOS was not
installed/scored. Voice-change statistics have one pair and no significance
claim. Barge-in has only two samples. No physical Pi, acoustic p95 or busy-worker
run is claimed. The upstream report's fixed Raspberry Pi title is a template;
its measured device card is Darwin/16GB.

**Next unpassed acceptance gate:** reduce accepted ASR final delay and repeat
the pinned test to meet ASR <=0.8s and E2E <=4s at mean and p95, with TTS p95
<=0.6s. Independent trials additionally need a hard session reset, qualified
addressee/overlap handling, more rounds and a configured content judge. The
spec's 1s/250ms acoustic targets and Raspberry Pi qualification remain unpassed.
Reports, exact commands, source pins, failure receipts and test counts are in
[course benchmark evidence](evidence/2026-11-07/course-benchmark/README.md) and
[BENCHMARK](BENCHMARK.md).

## November 7: speech models and service verified

Whisper `mlx-community/whisper-large-v3-turbo` and Kokoro
`mlx-community/Kokoro-82M-bf16` / `af_heart` pass actual native and authenticated
HTTP inference. The earlier November 4 stalls did not reproduce in these bounded
GPU runs; those failed receipts remain historical failures. No model substitution
or provider/billing change was used.

Changes in `2fdc48e` and `047c4ec`:

- Startup generates and recognizes a known phrase before binding the HTTP
  listener. Failed warm-up closes resources and cannot advertise readiness.
- Empty or malformed first TTS audio is rejected before HTTP success. RED
  regressions reproduced empty audio returning HTTP 200 and malformed framing.
- `./scripts/me3.sh speech --check --output .local/voice-check.wav` performs a
  real synthetic TTS-to-ASR check and saves an optional 24kHz WAV sample.
- A parent owns the native speech process. Startup/self-check deadlines are
  90 seconds with bounded process-group cleanup; shutdown kills/reaps stuck
  native threads. Self-check output is capped at 64KiB while it is read.
  Review reproduced and regressions now protect blocked native work, descendants
  holding stdout and excessive output. Independent review found no remaining
  Important/Critical issues in the fix pass.
- A private local speech token and matching ASR/TTS client keys were configured
  in ignored mode-0600 `.env`; foreground and Pi settings were preserved.

| Verification track | Observed result |
| --- | --- |
| Actual native GPU and exact models | Final cold self-check recognized its 2.6s generated phrase; 13.134s total |
| Actual authenticated HTTP speech | 6/6 checks passed, including unauthorized/model rejection, word timestamps and concurrent ASR/TTS |
| Warm HTTP samples | TTS first PCM 0.290s / 0.501s; ASR 2.721s / 2.786s |
| Concurrent HTTP sample | Both completed; TTS first PCM 2.003s, ASR 2.934s |
| Actual Pipecat/VAD/SmartTurn/Whisper/Qwen/Kokoro | Generated question produced audio for “That's 42.”; 91 input frames continued during output |
| Live 12s window | No speech detected; operator reported hearing the cue but missing the window; not passed |
| Live 30s open-mic retry | Numbers recognized and audio sent to headset, but expected completed answer not confirmed; operator heard another/clipped reply; not passed |
| Live single-turn retry | 480,000 frames in the 30s window but no detected speech/model response; operator reported missing that window; not passed |
| Manual-start single-turn live test | **Passed**: question numbers recognized, complete 42 reply sent; operator confirmed a clear/complete answer and reported excessive latency |
| Fresh installed full suite | **131 passed, 0 failures, 0 skips**, 5.601s |
| Guarded service shutdown | Parent exited successfully; listener closed |

A single-turn microphone diagnostic isolates model/device function from
subsequent interruption events. A manual Start dialog solved the missed timing
windows; it opens the microphone only after an explicit Start click. That run
passed automatic checks and the operator confirmed clear/complete playback.
Its two ASR calls took 2.898s and 2.867s; VAD stop to speech submission was
5.083s, followed by 0.368s to first TTS PCM. The reported 25.082s from listening
window opening to first output includes the operator's wait before speaking;
it is not a model-response latency. The latency remains unacceptable to the
operator and is the next active performance issue.
Live diagnostics use
explicit course preactivation with job actions disabled; they do not qualify
ownership or natural duplex behavior. No microphone recordings or user
transcripts are retained. The installed multipart spool threshold is 1MiB,
above the enforced 600,000-byte request limit; uploads remain in memory.

The generated-input pipeline took 32.356s in one run, including about 22.477s
between committed transcript and speech submission. Separate real Qwen requests
took 26.182s and 0.233s to first text. The cause of that variable provider wait
is unverified. Slow samples are retained; none establishes the proposed 1s
acoustic response target. No acoustic p95 or scored benchmark is claimed.

Reproduction, pins, test logs and a synthetic voice sample are in
[November 7 D2 evidence](evidence/2026-11-07/d2/README.md).
D2's model/service and controlled single-turn headphone portions pass. Natural
duplex interaction and performance remain unqualified. The operator requested
the current upstream course benchmark to quantify the remaining gaps.
Normal voice mode still requires D3 wake and real speaker/overlap/addressee
verification. Cached backchannels, uncertainty handling, word-level playback
accounting, long dictation, real website/browser checks, dataset scoring,
acoustic targets and Raspberry Pi qualification remain open.

## November 6: D1 model access and runtime lifetime gate passed

After the operator completed Pi sign-in, real inference succeeded with both
explicit selections: foreground `Qwen/Qwen3.8-27B` and worker
`openai-codex/gpt-6.1-sol`. No credentials, account settings, billing or models
were changed by verification.

- **Real foreground: 2/2 checks passed again.** Marker and arithmetic responses
  matched. First text arrived in 0.185469 s and 0.088029 s; full request times
  were 0.295845 s and 0.119244 s. The production adapter verified the exact
  response model, requested thinking disabled, and observed no reasoning or
  tool-call deltas.
- **Real Pi inference: passed.** `ME3_D1_PI_OK` returned in 4.600206 s after
  settlement. RPC selection matched before and after the request. The saved
  assistant response metadata also reports `openai-codex/gpt-6.1-sol` and normal
  `stop` termination, for both the smoke request and the job below. Worker
  tools/extensions/context discovery remained disabled.
- **Actual runtime with both real models: 9/9 checks passed.** A Pi prompt was
  in flight and its durable job was running while Qwen answered `42` in
  0.249421 s. `AgentRuntime.end_session` left that job running and the same Pi
  process alive. The job completed afterward with `ME3_D1_JOB_OK`; the ended
  session received no completion. Another owner could not retrieve it. The
  original owner reconnected and explicitly retrieved/delivered the result.
  This exercised trusted text sessions and the actual session-ending code;
  no physical voice capture, ASR, TTS or acoustic delivery was used.
- **Fresh installed full suite: 120 passed, 0 failures, 0 skips**, in 4.242 s.

Tested source: `94a0eeb1af36ca1ee0105d770f89bbf25362790d`. Receipts and methods
are in [the authenticated D1 evidence](evidence/2026-11-06/d1/authenticated/README.md).
The earlier authentication failure below is retained. These few text timings
are not p95 measurements or acoustic benchmark qualification. D1 is complete
at the model-access/runtime boundary; the next deliverable is D2, stable real
Mac Whisper/Kokoro inference and speech pipeline qualification. Real website
build/revision/browser verification, ownership, acoustic and Pi hardware gates
remain unpassed.

## November 6: initial D1 check before Pi sign-in

The operator configured foreground `Qwen/Qwen3.8-27B` and selected Pi worker
`openai-codex/gpt-6.1-sol`. These are explicit operator selections, not model
fallbacks. The foreground endpoint and credentials remain in the ignored `.env`.

- **Real foreground provider: 2/2 checks passed.** The exact marker and arithmetic
  requests returned `ME3_D1_FOREGROUND_OK` and `42`. First content arrived in
  0.181676 s and 0.080826 s; complete streamed requests took 0.291573 s and
  0.113699 s. The production adapter verified the exact response model ID,
  requested thinking disabled, and observed no reasoning or tool-call deltas.
  These are two text samples, not p95 or acoustic benchmark measurements.
- **Real controller with Qwen: 2/2 checks passed.** The actual runtime/controller
  delivered `ACK`, then recalled `amber falcon` on the second turn. Turn totals
  were 0.214655 s and 0.138173 s. Delivery was a text callback; no ASR, TTS,
  microphone or acoustic playback was exercised.
- **Pi provider inference: blocked, not passed.** Local RPC verified the exact
  selected provider/model, but the prompt was rejected: `No API key found for
  openai-codex.` The isolated Pi auth file has no entry for that provider and no
  worker API-key forwarding is configured. The supported next step is operator
  sign-in through `./scripts/me3.sh pi` and `/login`; no account, billing or model
  setting was changed. No successful worker inference or real website job is
  claimed.
- **Fresh installed full suite: 120 passed, 0 failures, 0 skips**, in 5.357 s.
  This is regression evidence, separate from the provider checks above.

Source tested: `2d8b7d25aa0f13d5a0feb16bdf1a380cb8fb551b`. Sanitized receipts
and the full suite log are in [evidence/2026-11-06/d1](evidence/2026-11-06/d1).
At this point D1 remained partial pending a real authenticated Pi request; the
later check above resolves that blocker. The separate Mac speech stalls and
ownership/acoustic/hardware gates below remain unpassed.

## November 4 implementation baseline

The active branch is `feat/pi-full-duplex-v1`, descended from prototype
`642cc73`. Pi.dev is the default worker; the controller remains harness-neutral.
This report supersedes the older verification notes preserved below.

## Implemented

1. Distinct worker/foreground configuration, explicit exact model selection,
   dependency-isolated runtime and long-lived job ownership independent of voice.
2. Bounded rolling ASR snapshots, timestamped revisions/stable prefixes/commits,
   cancellable streamed clauses, cross-session/epoch audio tokens, output fencing,
   and ordered whole-clause transport receipts. Provisional pause retains PCM.
3. Wake candidates, deliberate enrollment, session-local reference erasure,
   strict owner/addressee/overlap evidence, inactivity revocation, SmartTurn
   readiness and inference-independent local mute/stop controls.
4. Persistent per-job Pi RPC sessions, exact model/provider verification before
   prompting, settlement/error checks, tool-disabled generation and host-owned
   scoped static website builds with real Node syntax checks and hash receipts.
5. Durable owner-filtered/idempotent jobs; revisions/cancellation/results; grouped
   deferred notices; explicit focus and return; read-only revision-bound loopback
   previews; no model-returned command execution or automatic public deployment.
6. Setup/launch/diagnostic commands, isolated Mac speech service, optional AEC3
   playback-reference front end, declared benchmark profiles and recorded probes.

All implementation stages have code and regression coverage. **Full specification
acceptance is not complete.** The HTTP speaker-verifier adapter is an integration
boundary, not a bundled/qualified identity, overlap or addressee engine. Cached
outgoing Kokoro backchannels, calibrated uncertain-entity confirmation,
word-aligned heard-prefix accounting, long-dictation
stitching, licensed Krisp behavior, live-provider website/browser behavior and
all acoustic/target-hardware gates remain open.

## Test progression and independent review

| Stage | Full local suite | Evidence |
| --- | --- | --- |
| Configuration/runtime | 68 tests; 67 passed, 1 absent-Pipecat skip | stage1-suite.txt |
| Incremental/playback | 75 passed, 0 skips | stage2-suite.txt |
| Ownership/turns | 83 passed, 0 skips | stage3-suite.txt |
| Pi/static websites | 90 passed, 0 skips | stage4-suite.txt |
| Results/context | 98 passed, 0 skips | stage5-suite.txt |
| Final integration | **120 passed, 0 failures, 0 skips** | stage6-suite.txt |

Every stage has preceding RED evidence. The final independent reviewer found
five material issues: idle ownership expiry, speech suppression with running
focus, preview reconnect lifetime, silent provider failures and repeated-request
deduplication. Regressions reproduced each; fixes also cover late enrollment
across mute and bounded speech-service admission, including native calls still running after
HTTP cancellation. Further regressions fence
cross-session playback tokens, failed-probe readiness, ASR snapshot overflow,
completed-job queue capacity and duplicate active revisions.
Model output containing host-command text is verified inert.

An intermediate 114-test run failed the existing legacy console's unchanged
three-second process-start timeout during host slowdown. That failure is retained
in `stage6-contention-failure.txt`; a subsequent quiet run passed 114/114 without
relaxing its timeout. The final receipt includes later regressions and formatting.
Global Python initially had MCP 2.x, incompatible with the declared MCP <2;
that failed run is retained. Current tests use the installed isolated MCP 1.30.0.

## Actual local measurements, separate from simulations

- Installed Pi 0.84.2 accepted RPC and reported exactly
  `openai-codex/gpt-5.6-sol`. No provider prompt was used for this check. The
  isolated auth directory has not been signed in; account entitlement/inference
  remains unverified. Installed provider documentation supports ChatGPT
  subscription sign-in and explicitly selected API-key providers.
- Pipecat source `6f777a0...` installed and its API smoke ran. The scheduling
  regression runs actual Pipecat processors with fixture inference/in-process
  transport; it proves receipt ordering, not acoustic delivery.
- macOS enumerated 7 audio devices (5 with input, 5 with output capability).
  A one-second simultaneous native input/output smoke captured 15,360 input
  frames and played 24,000 silence frames; zero callback status errors. Input
  samples were immediately discarded; no microphone recording was saved.
- Real bundled SmartTurn ONNX synthetic-silence smoke completed in approximately
  0.365 s in the initial probe. Its COMPLETE output on that artificial clip is
  not a behavioral score; readiness still requires usable committed ASR.
- Actual WebRTC AEC3/reference-adapter smoke processed 50 synthetic 20ms frames
  in approximately 0.399 s including adapter/import overhead. No physical echo
  reduction, voice preservation, double-talk or acoustic stop latency was measured.
- MLX speech dependencies installed separately: Python 3.12.13, mlx-whisper
  0.4.3, mlx-audio 0.6.4 and Misaki 0.9.4. Misaki rejects Python 3.13; that
  concrete installation blocker and its Python-3.12 resolution are recorded.
- Exact Whisper large-v3-turbo weights were downloaded, preserving the cached
  smaller Whisper models. Kokoro uses the cached requested bf16 model. A real
  synthetic roundtrip stalled before the first Kokoro PCM and was stopped;
  separate exact-model Whisper inference exceeded a hard 45-second bound and
  was terminated. **Neither is passed.** There is no valid live speech latency
  or successful MLX roundtrip result. See mlx-roundtrip.json and whisper-probe.txt.
- Simulator benchmark: 20 trials per idle/busy-worker track, with artificial
  model delays and request-to-text clocks. Its metrics/source hashes are in
  simulation-final/metrics.json (and the earlier simulation/ receipt). These timings are explicitly not acoustic/model
  latency and cannot establish the <=250ms or <=1s proposed p95 targets.

## Benchmark and deployment

The external benchmark was fetched at
`106ac8e543a5fd996e254a87e69fa101bfd27a42`. Its launcher/rate check returned READY
for 16kHz input/24kHz output. The scorer was not edited; all score-module hashes
and clean external Git state are recorded in benchmark-scorer.json. No dataset,
judge or scored acoustic run was executed. Course ownership bypass is global;
end-to-end ownership must be evaluated separately, with wake/verification enabled.

No Raspberry Pi was attached or qualified. No 30-minute soak, controlled
idle/busy M2 contention qualification, accents/replay ownership dataset or physical
speakerphone test was run. Mac software/device smoke cannot qualify the Pi4.
The standalone course rubric and second Markdown attachment were not available;
the attached November 4 spec and the user's six stage names were used.

## November 4 unpassed acceptance gates (historical; see updates above)

**Stable real Mac speech inference and pipeline qualification.** Resolve the
recorded Kokoro/Whisper stalls, choose the speech service token in `.env`, and
run the actual end-to-end headphone pipeline. Independently, supply the exact
foreground endpoint/model/API settings and authenticate Pi, then verify real
foreground/Pi inference and a built/revised website. Live owner mode additionally
requires a real authenticated speaker/overlap/addressee verifier service.
Do not turn missing credentials or these unpassed implementations/tests into
simulation successes. Setup/launch commands and remaining boundaries are in
[SETUP.md](SETUP.md). Evidence lives under `docs/evidence/2026-11-04/`.

---

# Historical prototype verification

# Duplex prototype verification — 2026-11-02

## Observed in this implementation session

The new overlay test suite ran on Linux/Python 3.13. Three initial test batches
first failed because their implementation modules did not exist. After
implementation, a self-review identified a pending-ASR race. Two regression tests
reproduced it: VAD silence could release a notice or an older response before the
new transcript arrived. Both passed after separating acoustic silence from
finalized-turn permission.

The final new suite has **31 tests: 30 pass, 1 explicit skip**. The skipped test
requires real Pipecat imports. Tests cover lexical policy, pending-ASR/floor races,
independent jobs, stale response fencing, deferred/retried notices, errors, bounded
subprocess output, cancellation/reaping, timeout, Pi settled-event handling, and
explicit provider configuration. Subprocesses are fixture programs, not Hermes/Pi.

`python -m me3.duplex_demo` ran successfully and asserted five control invariants.
It is an in-memory simulation. Compile checks passed for the new source, tests
and benchmark entry. New Python source lines are at most 79 characters; no
external style checker was available. No independent reviewer agent was available;
the review was performed in the implementation session.

## Not verified

- The old repository's full test suite was not rerun locally: the environment
  could read GitHub through the connector but could not clone/install through
  shell networking. The overlay preserves the old Supervisor unchanged.
- Pipecat was not installed; pipeline execution, provider behavior and actual
  playback receipts were not run. The API smoke test is honestly skipped.
- Real Hermes/Pi startup and inference, live microphone/speaker, MLX/Kokoro
  compatibility, AEC, M2/Pi4 throughput and network contention remain unmeasured.
- No Full-Duplex-Bench dataset was executed or scored. There are no acoustic
  latency results, no human acceptance result, and no speech-to-speech parity claim.
- The formal ME3 rubric and full other-chat transcript were not retrieved. Prior
  requirements came from the committed project documentation and this request.

## Publication and review scope

The new branch builds on `perliminary` at `6a044dba...`; it does not rewrite main,
rename old branches, replace the old SQLite supervisor or modify the benchmark.
The source pins are inspected compatibility targets, not a transitive dependency
lock. A source-compatible build still needs an installed-runtime smoke test.

First qualification: install the exact sources and actual providers; run the
full repository tests; run the optional Pipecat smoke; test microphone with
headphones; test interruption flushing and transport receipts; then run one
course-benchmark round with recordings and failure denominators. Replace per-call
process startup and buffered ASR/LLM only after preserving this regression suite.

## Post-publication CI and pipe-cleanup correction

GitHub Actions run `41455864296`, job `125312236109`, tested the complete
repository on Ubuntu/Python 3.12.15: **60 tests, 59 passed, 1 skipped**. The
existing SQLite/persistence suite and actual MCP SDK smoke passed, as did the
legacy demo, simulator benchmark and compile checks. Pipecat remained absent.

Although CI concluded success, its logs exposed an unclosed stdout transport
after the output-limit test. A new regression reproduced the issue locally:
the child had exited but stdout had not reached EOF. Teardown now closes stdin
and drains unread stdout concurrently with process termination, then waits for
both output pipes instead of cancelling the stderr reader prematurely.

After this correction, the local new suite reports **32 tests, 31 passed,
1 skipped**, with ResourceWarning reporting enabled and no cleanup warning in
the captured log. The deterministic demo and compilation also passed. This
supersedes the local counts above. The initial CI receipt applies to commit
`2629613`; the correction requires its own subsequent CI receipt. Neither run
provides live audio, real Hermes/Pi inference or acoustic benchmark evidence.
