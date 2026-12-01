# Why the ME4 voice and document benchmarks scored poorly

The course voice run already used Pi. The original document run used direct OpenAI Responses. For this diagnosis, the installed Pi.dev 0.84.2 foreground used the checkout's `pi-fast` configuration, `openai-codex` provider and `gpt-6-luna` model. The configured Pi worker (`gpt-6.1-sol`) independently reviewed the timing and retrieval evidence. The figures below come from the recordings, controlled replays and scorer outputs. [Original benchmark](README.md) · [Pi worker's review](../../../.local/benchmarks/me4-20261202/pi-diagnosis/pi-review.txt)

## Where the voice budget goes

Across 30 scheduled phrases, one trial disconnected. Of the other 29, all emitted a committed ASR mark, 17 reached a TTS request, 15 produced a first TTS buffer, and nine produced a playback mark. The scorer recovered two additional timings from recorded audio. In the 12 trials without a TTS request, one console session reported a missing source reference. The other eleven ended without logging an answer or a foreground error. These traces cannot assign every miss to a single cause.

The median time remaining in the recording after the ASR mark was 6.98 s (29 trials). On trials with the respective marks, the median ASR-to-TTS-request interval was 4.87 s (17), request-to-first-PCM was 1.30 s (15), and first-PCM-to-playback-mark was 0.46 s (9). These intervals describe different subsets. The benchmark wrapper restarts the complete console between recordings.

A separate diagnostic replay sent four ordinary course prompts through the actual foreground path with empty history. Each prompt ran once with a fresh Pi process, then again with that process warm. Times below are medians from the start of a committed request. They exclude ASR and playback. The four pairs are too few for a production latency estimate.

| Checkpoint | Fresh process | Warm process |
| --- | ---: | ---: |
| Model request sent | 1.71 s | 0.06 s |
| First Pi text delta | 3.43 s | 1.65 s |
| Foreground returned or rejected the complete presentation | 7.70 s | 6.09 s |

One fresh request took 19.72 s before model dispatch. The replay measured neither its OS-level cause nor isolated provider load. The production foreground gathers every JSON delta, waits for Pi settlement and validates a terminal presentation before requesting speech. The first delta can contain JSON syntax rather than speakable content. Independently, local Piper rendered three identical cold/warm text pairs. Median time to first returned PCM fell from 1.73 s cold to 0.13 s warm. This adapter renders a whole utterance before returning its buffer. [Pi timing events](../../../.local/benchmarks/me4-20261202/pi-diagnosis/voice.jsonl) · [Piper events](../../../.local/benchmarks/me4-20261202/pi-diagnosis/piper.jsonl)

A separate routing failure was reproducible. Each of the three transcripts for “How do I get started with painting?” selected CNN lecture material. The index contained zero matches for “painting”. Matching “get” and “started” on one passage satisfied the current threshold. In the paired Pi replay, the cold answer failed the source-reference check and the warm answer failed the visual-fallback check. This explains a concrete way an unrelated spoken question can produce silence. [Lecture matching](../../../me3/lecture_match.py) · [Presentation generation](../../../integrations/me4/backend.py)

## What limits document retrieval

The current retriever limits ranked passages to four before converting them to distinct pages. A diagnostic replay reproduced every saved four-hit ranking. Expanding candidate depth while holding the index, terms, lexical ranks, corpus and 533 relevance judgments fixed gave the following results.

| Return policy | CS recall@10 | HR recall@10 | CS queries with no relevant page | HR queries with no relevant page |
| --- | ---: | ---: | ---: | ---: |
| Current four passages | 44.1% | 32.9% | 24/215 | 104/318 |
| Ten passages before page deduplication | 62.2% | 48.7% | 11/215 | 54/318 |
| Ten distinct pages | 64.4% | 50.9% | 11/215 | 51/318 |

On the 20 end-to-end practice questions, the four-hit policy returned all labeled relevant pages for five questions, some for fourteen and none for one. Returning a broader ranked list to the evaluator need not expand the evidence sent to the talker. These measurements establish a retrieval improvement. A separate end-to-end comparison would be needed to establish an answer-quality improvement. [Retrieval counterfactual and voice timing subsets](../../../.local/benchmarks/me4-20261202/pi-diagnosis/evidence.json)

## Answer quality with Pi

The Pi run completed the same 70 practice requests with the same saved page rankings and the same GPT-4.1 grading procedure. The runner resumed after an interruption. All 50 answer requests have outcomes, and the judge reported zero failed calls. Each benchmark question starts a new foreground process. The observed latency includes startup, tool-free Pi RPC, generation, validation and the HTTP bridge. Other diagnostic probes overlapped part of the run.

| Measure | Original direct Responses | Current Pi foreground |
| --- | ---: | ---: |
| Strictly correct, supplied reference pages | 11/20 | 7/20 |
| Strictly correct, end to end | 8/20 | 8/20 |
| CRAG accurate / hallucinated / missing | 3 / 2 / 5 | 2 / 2 / 6 |
| Application errors across 50 answer requests | 7 | 8 |
| Median time to complete JSON answer | 4.14 s (29 eligible) | 8.10 s (27 eligible) |

Seven Pi presentations depended on a visual and omitted the accessible speech fallback. One other grounded answer omitted its source reference. The host rejected all eight. Direct Responses had also produced both error types. Validation catches the errors; repairing the output contract upstream would preserve the checks. The comparison used one sampled run per configuration and does not establish an intrinsic difference in provider speed or capability. [Matched Pi benchmark report](../../../.local/benchmarks/me4-20261202/pi-diagnosis/runs/pi-current/20261202-004207/report.html)

Two follow-up checks separated evidence packaging from scoring.

- All 20 reference-page cases clipped at least one supplied Markdown page at 1,800 characters. None of their questions triggered the adapter's image keyword rule. Replaying all 20 with their complete page transcriptions and the same Pi foreground still yielded 7/20 strictly correct. This was a fresh generation per question. Providing more text alone did not raise aggregate accuracy in this replay.
- In a separate 20-question end-to-end replay, the same generated presentation was graded twice, first as spoken and then with its model-authored Markdown or tables included. Strictly correct increased from 8/20 to 9/20. Source excerpts were excluded from the displayed-answer grade. Scoring speech alone hid one complete answer but accounted for little of the overall shortfall.

The CRAG adapter supplies each of five page titles, up to 1,000 snippet characters and the first 1,800 body characters. In the Academy Awards case, the original pages contain both the expected name and the name Pi gave. Only the latter name appears in the excerpts Pi actually received. The expected stock ticker and two sports answer terms also occur farther into their supplied pages, outside the visible excerpts. These checks establish an evidence omission. They do not establish how Pi would have answered with different excerpts. [Paired results and counts](../../../.local/benchmarks/me4-20261202/pi-diagnosis/diagnosis.json)

## First changes to test

1. Keep Pi and Piper warm across foreground turns. Preserve conversation reset and stale-audio fencing independently of process lifetime. During the next digital run, record commit, foreground dispatch, first delta, validated speakable text, TTS request, first PCM, first playback and discard reason for every turn.
2. Handle ordinary conversation with a short speech response. Admit grounded or visual answers through a validated speech segment as soon as it is complete. Keep citation checks, visual fallback and single-speaker authority at delivery. Add the painting request as a negative routing case.
3. Retrieve ten distinct pages for ranking, then select evidence to fit the model's budget. Evaluate evidence selection and answer presentation on the same saved question IDs. Keep spoken-only and full displayed answers as separate measurements when qualifying the voice interface.
