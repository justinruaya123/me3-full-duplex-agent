# ME4 provider contracts

The Windows Beemo launcher starts one local Rust session and a Python adapter.
The foreground model and delegated worker have separate settings. Changing
the worker preserves the selected voice and foreground model. The launcher
loads the selected environment file once. Process settings take precedence.
See [setup and example commands](SETUP.md#me4-replacement).

| Boundary | Input and output | Selection and limits |
| --- | --- | --- |
| Rust session | Typed text or a matching final and committed utterance. Returns a turn revision, then validates the foreground presentation against host-granted evidence IDs. | Private inherited pipes, up to 128 KiB per record. Keeps six delivered exchanges. A typed turn advances the revision. Reset clears conversation history and media state. |
| Cascaded media | Streaming ASR, local Silero and SmartTurn, followed by local Beemo playback. Only a committed turn can dispatch work. | Default Deepgram credential is `DEEPGRAM_API_KEY`. The installed Piper voice and runtime settings are recorded in [the asset lock](../models.lock.json). |
| Native Live | The native provider owns audio for this profile. A client delegation and timestamped transcript produce an operator-reviewable request. A confirmed request enters the same local backend. | `--profile live` uses the existing OpenAI Live transport. Transcript revisions invalidate a pending review. Replies carry the provider's delegation ID. The adapter sends a short console pointer when a reply exceeds its native commentary budget. |
| Foreground inference | A question, delivered history, and any reopened evidence or page images. Returns terminal [PresentationV1](../contracts/presentation.schema.json). | Existing foreground configuration or explicit `ME3_FOREGROUND_PROFILE=responses`. The Responses adapter uses strict structured output and disables storage. Ordinary text, tables and source views are supported. Visual-dependent speech uses its accessible fallback until the renderer supplies an acknowledgment. |
| Pi.dev worker | Locally supervised, bounded drafting job, launched through the installed Pi RPC adapter. The operator reads completed results in the console. | `ME3_HARNESS=pi`. The Windows install can run the bundled JavaScript entry under the configured Node runtime. Worker model and provider settings come from the existing environment. |
| Hermes worker | The same local supervisor runs a pinned Hermes checkout with the selected Python interpreter. Partial, interrupted or failed model responses fail the job. | `ME3_HARNESS=hermes` plus a model. Supported source revisions are `2b31d7b283191b8069311fd3514ee89419f76516` and `5b147ab036d6d19131bff8d20701b5001eab844a`. Set `ME3_HERMES_API_KEY_ENV` to forward an explicitly named provider credential. The Windows trial used the latter revision. |
| Retrieval and lookup | The local host searches the selected SQLite collection. It supplies up to four passages and, for visual questions, up to two original page images. A public search needs a standalone public query. | `/files` and `/lookup` explicitly select the route. Mixed requests pass the scoped public clause to Brave. Per-turn grants identify reopened sources. The Files pane reports the material supplied to the model. |

The local supervisor persists jobs and artifacts. A foreground interruption
leaves running work under that supervisor. A shutdown interrupts remaining
jobs. Completion updates the Agents pane. Reading a result requires an
operator request. One-shot `ask` accepts questions and directs draft requests
to a persistent console. Worker results have no direct playback capability.

The current trial covers the installed adapters and source views described
above. Renderer acknowledgments, persistent delivery receipts across restarts,
branch-aware conversation replay, broader tool permissions and long-running
resource qualification remain open. [Measured evidence](BASELINE.md)
