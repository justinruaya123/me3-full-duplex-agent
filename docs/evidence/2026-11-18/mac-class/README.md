# November 18 Mac APUS class benchmark

The unchanged class scorer completed one duplex round and three stage phrases with seed 231. All **13/13 queue items** ran, producing **17 recording variants** including the four clean twins. The assistant returned **0/3 audible stage replies** inside the official recording windows. This profile failed conversational acceptance. [Upstream repository](https://github.com/trueshotjames/ai231-me3-full-duplex-benchmarking) · [Official results](results.json) · [Per-recording outcomes](events.jsonl) · [Stage marks](stage_latency.json)

| What the class harness measured | Result |
| --- | --- |
| Three stage phrases | 3/3 ASR finals, mean 1.743 s, WER 4.55%. Zero eligible E2E, LLM first-token or TTS first-audio measurements. |
| Pauses and background speech | Silent during 2/2 pause clips and 2/2 false-turn clips. |
| Ordinary turn | Missed the 1/1 expected response. |
| Original interruption | Stopped after 188 ms on the software clock, then missed the follow-up. One eligible event. |
| V1.5 trials | All four main trials missed the initial reply, so none of the four overlaps played. All four clean reference trials also missed the reply. |
| Judging | Timing and faster-whisper small scoring ran. No semantic judge or UTMOS. |

## Run details

- Class checkout `57eaddbc188ce9a19b8fd002b575f703426956f4`. ME3 was an editable working tree based on `edae1a1`. Apple M2 Mac14,2, 16 GiB, macOS 26.5.2 (25F84), arm64.
- One Mac ran the benchmark, authenticated loopback MLX Whisper large-v3-turbo service, CPU sherpa-onnx Kokoro int8 v1.0 voice 0, and an MLX OpenAI-compatible foreground endpoint. APUS-OpenJev-v1-4B-MLX-8bit revision `40ef34e5aab647ee5b1adfacd0f8dcc607b096ee`, model-file Hub SHA-256 `c9c800e0eab3826d811f8d84d04abdacc69464f150438dcc32afbbec67b4e315`. The server disabled thinking. The completed run configured the literal end-of-message stop string. [Published model](https://huggingface.co/apus-ailab/APUS-OpenJev-v1-4B-MLX-8bit) · [Client model hashes](../../../DEPLOYMENT_2026-11-18.md)
- The upstream adapter sent real 16 kHz input over loopback WebSocket and recorded 24 kHz output. The course profile bypassed owner verification. There were no physical audio devices, active delegated jobs, remote Pi or external model charges. Every recording had its own ME3 runtime. The report template's Raspberry Pi heading is upstream wording.
- Run `2026-11-18_19-48-32`. After the tenth queue item the upstream runner waited for a terminal key because five expected replies were silent. Its official `--resume` resumed the remaining three items in the same run, with the same model, configuration and seed. The final report includes all misses. The gap between segments makes the elapsed session time unsuitable for throughput comparisons.
- Earlier attempt `2026-11-18_19-33-46` completed 6/13 queue items. An overlapping series of VAD stop notifications exhausted the final transcription queue and the assistant disconnected. Its speaker-stage marks yielded three measurements (mean 5.79 s), while the recorder heard replies within the window for 2/3 phrases. That attempt had no explicit end-of-message stop string. ME3 now schedules one final per VAD onset. [First attempt receipt](first-attempt.json)

The scorer's one 188 ms software event cannot establish a physical p95. The target-device gate needs 100 eligible events per claimed stratum and a 30-minute soak. The historical November 7 run used a different foreground model and TTS route. [Historical results](../../2026-11-07/course-benchmark/README.md)


## Separate startup diagnostics

After the class round, two attempts exercised a three-phrase warm-start profile with the MLX prompt cache, prompt concurrency and decode concurrency each set to one. The first attempt's temporary Whisper service had reached its lifetime limit; the assistant disconnected on the first input, leaving zero scored recordings. After restarting Whisper on the same authenticated route, a synthetic rain question transcribed successfully and APUS returned “4” to a simple text prompt. First token took 19.57 s and completion took 21.82 s on that fresh model server. The official assistant's connection then exceeded its 40-second startup deadline before it could record any phrase. Available disk space on the Mac reached 164 MiB during that attempt. These attempts produced zero eligible end-to-end warm-start timings. [Expired-service queue](expired-service.json) · [Warm-start receipt](warm-start.json)
