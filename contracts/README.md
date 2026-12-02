# ME4 document turns

The console opens one local Rust session with a v1 `rag_session` event. It supplies a fresh session ID and an owner/capability fingerprint derived from the selected owner and collection. The controller acknowledges with `rag_ready`. The console requires this capability for each current turn. Legacy controller clients retain their original protocol.

1. A committed audio turn or typed request produces an `answer` event. Its `turn_key` binds the session, owner scope, revision and nullable media epoch. Its `intent` carries the original transcript, resolved search text, required roles and delivered anchors. The host checks requested scopes against its local catalog.
2. The host reopens sources, checks the current index generation and source digests, and sends a single `rag_packet` before the first releasable record. Rust receives item and span handles. Excerpt and image bytes remain in the local retrieval and configured inference path. The packet uses canonical relative source paths and one-based physical PDF pages.
3. The provider can propose a decision and speech records through the v1 grounded draft schema. The host verifies each referenced span, applies its claim policy, and rechecks source freshness before incremental and terminal release. It wraps the unchanged SpeechV1 with its packet and turn key. The controller requires the same first record, including support and wording, in the terminal presentation. Host-issued clarification, error and progress outcomes have separate reason codes and confer no source grants.
4. A local adapter sends a v1 `rag_delivery` event carrying the key, packet ID, segment ID, modality and status. Only a completed software receipt can place the segment's evidence in spoken focus. Revisions fence stale receipts. Session reset or an owner/capability change clears private focus. General conversation history excludes grounded speech.

| Adapter | Delivery evidence | Effect on focus |
| --- | --- | --- |
| Cascaded actor with sample accounting | Completed synthesis, a clean initial reply buffer, nonzero signal and exact equality of submitted and callback-drained PCM frames | Admit the records in this playback operation. Counts measure software output. |
| Older cascaded actor or missing accounting | Started, partial, interrupted, deferred or unknown | Keep the material out of completed focus. |
| Native Live | Provider captions and native PCM have no local per-record completion acknowledgment | Show the grounded result locally. Only a generic notice can enter remote Live commentary. |
| Files and text console | A write or hover supplies no renderer acknowledgment. The user can type `/select S1` for a source in the current displayed packet. | Bind the selected source as a reference, without recording speech delivery. |

Rust rejects frames exceeding 128 KiB including the newline. Packet limits include four evidence parents, four authorized scopes and sixteen span handles per item. Runtime handle lengths are bounded in UTF-8 bytes. Delivered focus has a 4 KiB serialized limit. The local trace can correlate first PCM, callback onset and completion with the current turn. Acoustic onset requires a separate capture.

The source identity and span checks establish membership and freshness at release. Semantic support and physical listening require their own measurement. [Control contracts](rag.schema.json) · [Provider draft](grounded_draft.schema.json) · [PresentationV1](presentation.schema.json) · [Shared synthetic fixture](../tests/fixtures/voice_rag/contracts/v1.json)
