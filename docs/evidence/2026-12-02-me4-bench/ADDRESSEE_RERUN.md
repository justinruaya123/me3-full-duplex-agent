# Addressee and spoken-fallback rerun

The comparator is the [warm Pi and Beemo run](WARM_RERUN.md). Both runs used the Windows desktop, Deepgram, Silero, SmartTurn, a warm Pi foreground, validated segment playback and Beemo's pinned Piper model. The digital course restarted the application between recordings. The document and voice benchmarks overlapped on the same host.

## Changes under test

The local media adapter now checks the final transcript and up to eight seconds of recent PCM before committing a turn. It can discard a request explicitly addressed to someone else. Quiet audio also needs corroborating evidence, such as a self-directed announcement or a persistent tonal background between speech bursts. Addressing Beemo explicitly preserves the turn. Overlapping speech, a recent exchange or an invited response bypasses the acoustic check. The check adds no endpoint timer or model call. Capture level depends on the microphone and gain. A soft speaker with music nearby can resemble the same acoustic condition. The quiet-level reference uses half the nominal PCM16 amplitude given for active WebRTC speech. [Media gate](../../../beemo/runtime/me3/addressee.py) · [RFC 7874, section 4](https://www.rfc-editor.org/rfc/rfc7874.html#section-4)

Pi now receives instructions to make primary speech understandable without the display. When a segment references a visual and lacks a fallback, the selected foreground gets one request for the missing spoken alternatives. The host inserts only these strings, preserves the visual and citation IDs, and sends the completed presentation through Rust validation. A standalone first speech segment can still start playback immediately. The previous run retained rejection messages but did not preserve the ten rejected presentations, so it cannot show what the original fallback wording would have been. [Foreground adapter](../../../integrations/me4/backend.py) · [Rust presentation checks](../../../crates/bmod/src/presentation.rs)

## Voice benchmark

The unchanged course used seed 231, three rounds, the same ten latency phrases repeated three times, and the same direct PCM transport with faster-whisper small. Semantic judging and UTMOS were disabled. The final run overlapped the second document replay. Its opening phrases also overlapped the first voice run's offline scoring.

In the first rerun, false turns fell from 3/6 to 1/6. The remaining background statement reached Pi as an imperative after Deepgram omitted its first words. Missed explicit turns stayed at 1/3. End-to-end p95 improved from 5.02 s to 4.71 s. The first rerun finished 60/60 scheduled items and scored all 72 recording variants. In the final rerun, all six unrelated inputs produced silence in the captured assistant channel and none dispatched to Pi. [First course scorecard](../../../.local/fd-benchmark-20261107/runs/me4-windows/2026-12-02_01-47-59/results.html) · [First paired measurements](../../../.local/benchmarks/me4-20261202/voice-floor-20261202-014324/paired-floor-results.json)

| Digital course measure | Warm baseline | First rerun | Final rerun |
|---|---:|---:|---:|
| Scored false turns | 3/6 | 1/6 | 0/6 |
| Missed explicit turns | 1/3 | 1/3 | 1/3 |
| End-to-end timing coverage | 28/30 | 29/30 | 28/30 |
| Playback callbacks | 26/30 | 27/30 | 28/30 |
| Recordings with transcribed words beyond a listening cue | 25/30 | 27/30 | 28/30 |
| Official end-to-end mean / p95 | 4.13 / 5.02 s | 4.00 / 4.71 s | 4.38 / 4.90 s |

The official mean rose. The warm mean included two near-zero audio timings from listening cues. Every final timing came from a playback callback. On 24 paired recordings with substantive transcribed speech, mean time to onset fell from 4.69 to 4.60 s, and p95 from 5.25 to 5.06 s. Seventeen pairs were faster. On 25 paired callbacks, mean time fell from 4.47 to 4.34 s and p95 from 5.04 to 4.85 s. The course's 4-second p95 target remains open.

The warm and final runs each completed 59/60 scheduled items and scored 71/72 recording variants. In the final run one latency phrase disconnected before its audio reached Beemo. All 29 delivered latency phrases dispatched. Both runs missed the same explicit “time is up” turn. ASR final p95 went from 1.23 to 1.51 s, Pi first-token p95 from 2.32 to 1.98 s, and Piper first-buffer p95 from 0.35 to 0.42 s. The separate v1.5 side-talk/background semantic rates had no judged samples with semantic judging disabled. These are digital Windows measurements. [Final course scorecard](../../../.local/fd-benchmark-20261107/runs/me4-windows/2026-12-02_02-12-18/results.html) · [Matched callbacks and recording transcripts](../../../.local/benchmarks/me4-20261202/voice-floor-reflection-20261202-021150/paired-floor-results.json)

The positive “time is up” clip reached voice onset, but SmartTurn returned incomplete three times before capture ended. The final run had no ASR-final or Pi-dispatch mark for it. The addressee gate accepted its recorded audio in a separate replay using the warm transcript. Word error rate rose from 9.18% (30 phrases) to 11.82% (29). One FedEx repetition reached Pi's first token without reaching a Piper request in the recording, while four other recordings gained transcribed reply content. The final build's matched reply onsets were slightly slower than the first revision's, with a 0.19 s median increase across 25 substantive pairs. [Final versus first revision](../../../.local/benchmarks/me4-20261202/voice-floor-reflection-20261202-021150/paired-first-attempt.json)

## Document benchmark

In a separate provider smoke, a fixture intentionally omitted fallback speech for a table. The installed Pi foreground produced “Enrollment increased from 12 to 19 students.” in one correction. Rust accepted it with the existing source grant. Correction plus validation took 1.74 s on the warm process. [Correction probe and measured output](../../../.local/benchmarks/me4-20261202/voice-first-rag-0144/fallback-probe.json)

Both matched Pi reruns produced **zero missing-fallback rejections**, down from ten across 50 answer requests in the warm baseline. All ten previously rejected cases returned answers on both reruns. Pi still supplied optional visuals on 24 requests in the first rerun and 25 in the final rerun. All parseable first-pass presentations used independently speakable text, so none needed the correction request. The first rerun had a CRAG response with extra data after the JSON object. The final rerun returned all 50 answers. Both GPT-4.1 judging runs completed without failed calls. [First Pi result](../../../.local/benchmarks/me4-20261202/voice-first-rag-0144/pi-fast/runs/pi-current/20261202-014836/report.html) · [Final Pi result](../../../.local/benchmarks/me4-20261202/media-reflection-rag-0209/pi-fast/runs/pi-current/20261202-021229/report.html)

| Pi answer measure | Warm baseline | First rerun | Final rerun |
|---|---:|---:|---:|
| Strictly correct with reference pages | 7/20 | 13/20 | 13/20 |
| Strictly correct end to end | 9/20 | 9/20 | 12/20 |
| CRAG accurate / hallucinated / missing | 2 / 2 / 6 | 4 / 2 / 4 | 5 / 2 / 3 |
| Application failures | 10/50 | 1/50 | 0/50 |
| Complete JSON latency, median / p90 | 8.72 / 13.49 s (29 eligible) | 6.38 / 11.12 s (34 eligible) | 6.94 / 12.07 s (35 eligible) |

On 28 questions eligible in both the warm baseline and first rerun, the median paired time saving was 1.02 seconds. One end-to-end answer gained strict credit, another lost it, and four previously rejected computer-science answers received partial credit. On the final rerun, three end-to-end answers gained strict credit compared with the baseline and none lost it. Every top-ten page list matched the warm run across all 533 retrieval questions. Recall@10 stayed at 64.36% for computer science and 50.90% for HR. [Full retrieval scores](../../../.local/benchmarks/me4-20261202/media-reflection-rag-0209/pi-fast/full-retrieval.json)

The direct Responses control scored 7 → 11 → 14/20 with supplied pages and 9 → 10 → 10/20 end to end (warm baseline, first rerun, final rerun). CRAG went from 4/2/4 to 4/1/5 to 3/2/5 accurate/hallucinated/missing. Application errors went from 10/50 to 2/50 to 1/50. The last failure was a provider connection error on an end-to-end HR question. Both providers received identical first-four evidence lists on all 20 end-to-end questions in all runs. Among successful questions eligible in both the baseline and final run, Pi saved a median 1.10 s across 29 pairs and direct Responses took a median 0.37 s longer across 26 pairs. The answer scores vary across fresh generations on a small sample. [Final paired answers and timings](../../../.local/benchmarks/me4-20261202/media-reflection-rag-0209/warm-comparison.json) · [Final generation counts](../../../.local/benchmarks/me4-20261202/media-reflection-rag-0209/generation-summary.json) · [First rerun comparison](../../../.local/benchmarks/me4-20261202/voice-first-rag-0144/warm-comparison.json)

## Independent checks of the turn gate

Replaying the previous course recording up to each Deepgram final kept all 30 latency phrases and all three explicit conversational turns eligible. The gate withheld all five unrelated clips that produced a final. The sixth had no final. The median local check took under 1 ms in this replay. [Per-trial gate decisions](../../../.local/benchmarks/me4-20261202/voice-floor-20261202-014324/saved-input-gate.json)

The first revision kept **113/113 direct inputs** on separate course clips and rejected **2/18 unrelated inputs**. During its live course run, Deepgram shortened a background speaker's statement to “Take a nap.” The change removed the text evidence of self-address. The audio still contained a consistent delayed copy of the voice. The final revision looks for a prominent peak at a consistent delay across multiple speech windows and requires quiet input. Its tonal check also requires phase continuity across softer intervals, which protects unrelated syllables with similar pitches. [First revision, per-clip results](../../../.local/benchmarks/me4-regression-20261202-014844/holdout.json)

On the same fixed set the final gate kept **113/113 direct clips** and rejected **7/18 unrelated clips** (5/8 background, 2/3 TV/radio, 0/7 side talk). In an additional stress check it also kept all 113 direct clips at one eighth of their original amplitude. Both checks used reference transcripts, mono PCM and no ASR or inference. Selection excluded the matched clip IDs, source IDs and matching normalized text. These results limit claims about busy rooms and overheard conversation. [Final per-clip decisions](../../../.local/benchmarks/me4-reflection-20261202/holdout.json) · [Reduced-gain direct speech](../../../.local/benchmarks/me4-reflection-20261202/soft-direct.json)

## Regression checks

The final installed native benchmark passed 35 Python and 16 Node tests, with zero skips, and retrieved both frozen lecture-page fixtures. Seven Rust tests passed. Clippy, rustfmt, compileall and the duplex control demo passed. Windows Python discovery ran 441 tests with 18 failure reports, 85 error reports and 2 skips. The v1 subset ran 411 tests with 17 failure reports, 82 error reports and 2 skips. All failure/error identities and multiplicities matched the previous checkout. The full Node suite passed 37/39 with the same two failures. [Installed-checkout comparison](../../../.local/benchmarks/me4-reflection-checks-20261202-021227/comparison.json)
