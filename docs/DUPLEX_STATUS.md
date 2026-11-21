# Implementation and qualification status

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
