# November 18 handoff evidence

This run used an Apple Silicon Mac, an installed Python 3.13 client, and Python 3.12 for the MLX service. The service used cached weights, a per-run token, an ephemeral loopback port, and separate processes for inference and control. Both client configurations kept the output device closed. The input was synthetic speech. One Whisper transcription per route exactly matched “The local speech check is ready.”

| Route | Cold-client first PCM | Warm-client first PCM | Warm generation RTF | Whisper request |
| --- | ---: | ---: | ---: | ---: |
| Local sherpa-onnx 1.13.8, int8 Kokoro v1.0, speaker 0 | 9.446 s | 4.659 s | 2.215 | 1.951 s |
| Explicit HTTP, MLX Kokoro, af_heart | 1.576 s | 0.456 s | 0.209 | 3.226 s |

Each timing cell represents one utterance. The server had completed its normal model warmup before client measurements began. The two voice bundles and their output durations differ. Host load was uncontrolled. The server-mode file's child resource fields are cumulative client-process accounting from the preceding local test and cannot measure service CPU or memory. The current probe omits those fields' values for server mode. [Local route](loopback-local.json) · [Server route](loopback-server.json)

An independent client-only probe produced warm first PCM of 3.246 s and RTF 1.542. The initial development probe produced 1.770 s and RTF 0.842. The variation and missing device measurements leave the sustained real-time gate open. The configured LAN endpoint separately failed to connect. [Independent probe](client-tts-mac.json)

The installed Pi CLI exercised route enforcement, medium reasoning, settlement, revision isolation and rejection of a mismatched serving provider against a local transport fixture. OpenRouter's public catalog listed the selected models. The operator environment lacked OpenRouter and Brave credentials and a client-side speaker verifier. [Provider evidence](openrouter.json)

The unchanged course checkout was clean at `57eaddbc188ce9a19b8fd002b575f703426956f4`. Its launcher import check found the new local Kokoro route, server Whisper selection, 16/24 kHz audio rates and Gemini selection. Actual construction of the selected LLM roles required the missing OpenRouter key. The new profile produced zero course recordings and no score. Historical results retain their original configuration and denominators.

No Pi was available for an identified board, RAM, OS, Hailo interface or physical audio device reading. Target cold/warm and busy-worker strata, sustained RTF, underruns, audible response coverage, speakerphone echo/double-talk, interruption p95 and the 30-minute soak remain unmeasured. [Device procedure](../../DEPLOYMENT_2026-11-18.md) · [Controller simulation](control-demo.json)


The installed checkout passed 276/276 v1 tests and 306/306 full-suite tests, both with zero skips, plus the control demo and compileall. The full count includes the v1 tests. This checks local Chromium, SQLite, Pi RPC fixture transport and controller behavior. Earlier verification exposed an intermittent macOS permission error checking a terminating benchmark child process group. The local wrapper now polls within the existing timeout, and 50 repeated pairs of signal and explicit-stop checks passed. The upstream scorer remained untouched. [Source hashes, versions and test counts](verification.json)

## Supplemental spoken routing on the Mac

These trials fed synthesized 16 kHz audio into Pipecat and captured its 24 kHz output. The client used local Kokoro with authenticated MLX Whisper on loopback. Silero, SmartTurn, the controller, SQLite and the speech scheduler ran normally. A fixed foreground answer and a worker held open by the evaluator made overlap and job lifetime observable. The course profile bypassed owner verification. Each row below is one fresh session. Its checks share prerequisites.

| Scenario | Checks passed | What happened |
| --- | ---: | --- |
| [Original Mm-hmm, before routing fixes](spoken-before-routing-fix.json) | 0/5 | Whisper inserted a comma after “Background task” and the request went to conversation. Mm-hmm overlapped ongoing audio. The provisional “MM HUM” had no capture-ended decision within the observation window. |
| [Original Mm-hmm, after routing fixes](spoken-mm-hmm.json) | 0/5 | The first request had no final in its window. Whisper joined the delegation and rain question into one job. The acknowledgment therefore had no active foreground reply to overlap. The later snow request produced a new reply. |
| [Original Mm-hmm, warm-service diagnostic replay](spoken-mm-hmm-diagnostic.json) | 1/5 | The winter job reached the worker and survived. The spoken queue acknowledgment timed out. No rain reply was playing at acknowledgment onset. Whisper later combined rain, “Memhum”, and the snow correction into a single foreground turn. No output completion receipt arrived. |
| [Yeah positive control, after fixes](spoken-yeah.json) | 5/5 | The winter job stayed running through a rain question, an overlapping “Yeah”, and a spoken correction to snow. The same output context resumed after acknowledgment. The corrected reply produced 567,772 bytes and no old PCM followed cancellation. The original job completed on worker release. |
| [Disfluent task and spoken return](spoken-checkpoint.json) | 2/2 | Three provisional transcripts preceded one worker dispatch after the final summer-to-winter correction. After an unrelated rain question, “Go back” restored focus and read status matching the running job ID and revision. Its software receipt covered 461,414 bytes. |

The disfluency trial checked the actual instruction received by the fixture worker and the durable job checkpoint. Personal profile recall, restart, real model-generated draft quality and physical playback need separate trials. [Reproduction commands](../../BENCHMARK.md#supplemental-spoken-routing-and-checkpoint-checks)
