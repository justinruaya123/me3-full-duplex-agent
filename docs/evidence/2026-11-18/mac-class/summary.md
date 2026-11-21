# Full-Duplex Voice Agent on a Raspberry Pi

Student me3-mac-openjev-local · run 2026-11-18_19-48-32 · 2026-11-18

## 5 · Evaluation & Benchmark

| Metric | Definition | Target | Mean | p95 | n |
|---|---|---|---|---|---|
| E2E latency | end of speech → audio out | < 4.00 s | — | — | 0 |
| ASR final | end of speech → transcript | < 0.80 s | 1.74 s | 1.89 s | 3 |
| LLM TTFT | transcript → first token | < 1.50 s | — | — | 0 |
| TTS TTFB | text → first audio chunk | < 0.60 s | — | — | 0 |
| Barge-in | speech → playback stopped | < 0.80 s | 0.19 s | 0.19 s | 1 |
| WER | ASR accuracy on test set | < 15 % | 4.5 % | — | 3 |

- One clock: the assistant machine's monotonic clock; every stage timestamped (VAD end → ASR final → LLM 1st token → TTS 1st audio → speaker)
- E2E = speaker − VAD end; barge-in = stop − speech start
- 3 phrases × 1 runs; mean + p95; JSON log per run: stage_latency.json (per turn: trials/<id>/stages.jsonl)

Notes:
- E2E latency: no data in this run
- LLM TTFT: not reported: the assistant sent no stage marks (docs/STAGES.md)
- TTS TTFB: not reported: the assistant sent no stage marks (docs/STAGES.md)

## Results (deck 2)

Latency chart: latency_chart.svg

- RPi model / RAM: Darwin 25.5.0 · 16 GB
- Cooling: not stated
- Network: cloud: unknown · benchmark link: same machine, 0 ms round trip
- Date: 2026-11-18
- Model versions: harness pipecat 1.15.1.dev12, TTS_backend local, ASR mlx-community/whisper-large-v3-turbo, LLM /Users/jus/Documents/Grad/AI231/ME3/.local/models/openjev-4b-8bit, TTS kokoro-int8-multi-lang-v1_0, voice sid-0, VAD Silero, turn SmartTurn v3.2

## 3 · Context engineering: context size per run

| Context size | Median | Max | First → last call |
|---|---|---|---|
| Prompt tokens per LLM call (estimate) | 42 | 46 | 44 → 43 |
| Messages in context | 1 | 1 | 1 → 1 |
