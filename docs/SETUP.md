# Reproducible setup and qualification

For new setups, follow the [November 18 two-host deployment](DEPLOYMENT_2026-11-18.md). The earlier Mac profile below uses `ME3_TTS_BACKEND=server` for historical comparisons.

## Main Pi tools

Launch the main terminal with `./scripts/me3.sh agent`. To keep the microphone closed, add `--me3-voice-mode off`.

| Tool | Setup | Try it |
| --- | --- | --- |
| Brave Answers | Run `python3 start.py --brave-key` in a private terminal, and enter the credential for each plan you use. Restart Pi. Answers uses `BRAVE_ANSWERS_API_KEY` if supplied, otherwise `BRAVE_SEARCH_API_KEY`. | “Why do leaves change color?” requests a short, cited answer. |
| Brave Web Search | Uses `BRAVE_SEARCH_API_KEY` for the Search plan. | “What is the latest news about offshore wind?” or “Research offshore wind in the Philippines.” The terminal shows source links. |
| GitHub | Mac setup installs Git and GitHub CLI. Use `gh auth login` with the account that owns the action. The bundled `me3-github` skill describes the tool. Git needs a configured commit name and email. | “Clone OWNER/REPO.” “Commit index.html to OWNER/REPO with message Add homepage.” “Push OWNER/REPO.” “Publish GitHub Pages for OWNER/REPO from main at /.” |
| OpenIntelligentUI prototype | Mac setup installs the pinned streaming renderer. On an existing checkout run `./scripts/setup-openintelligentui.sh` with Node 22.19+ and npm. Uses the foreground Pi model. | “Prototype a tide dashboard with a range slider.” Open the loopback URL while Pi is writing. The finished HTML appears in `/me3 files`. |

A normal public question selects Brave automatically. Private workspace questions and contextual follow-ups stay in the conversation. News and research use Web Search with matching sources. Answers uses Brave’s generated text covered by citations, or excerpts if only those are available. A provider failure is reported to the operator.

GitHub checkouts live inside the current chat’s private work folder. Each operation shows its target and effect for confirmation in the terminal. Commit selects named session files. Push uploads the approved branch revision. Pages configures GitHub’s publishing source, and GitHub handles the subsequent deployment. A voice request uses a committed operator turn and the same terminal confirmation. The terminal reports tool results, and the voice controller can announce completion while the request is current.

The prototype preview renders partial HTML and CSS using the pinned OpenIntelligentUI renderer. Native controls such as sliders and disclosures work locally. The preview closes on chat shutdown, replacement by another prototype, or after 15 minutes. Saved HTML persists in the chat folder.

## One-command Mac setup

Run `python3 start.py` in the checkout. It checks the Mac prerequisites, installs the project’s Python environment and pinned Pi.dev CLI when needed, installs Chromium, and verifies or downloads the pinned local Kokoro bundle. The installer uses Homebrew for missing Git, GitHub CLI, Python 3.13, Node/npm, pkg-config or PortAudio. A Mac that already provides these prerequisites can run without Homebrew.

The hidden credential prompts cover Whisper, optional server Kokoro, OpenRouter, Brave, direct conversation and worker endpoints, and the speaker verifier. Enter keeps an existing value, including a reference to an environment variable. It also skips a key you do not use. Entered replacements are saved to the private client `.env` (or `ME3_ENV_FILE`). Pi account login is available through `/login` in the terminal. The selected speech and model services still require their own credentials when used.

| Command | Result |
| --- | --- |
| `python3 start.py` | Set up the client and open the configured Pi terminal. |
| `python3 start.py --setup-only` | Run the hidden key wizard and install the client, then exit with the microphone closed. |
| `python3 scripts/setup.py` | Run the same key wizard on its own. Enter keeps a saved value or skips an unused key. |
| `python3 start.py --demo` | Open Pi with trusted-room voice, using the configured Whisper endpoint. |
| `python3 start.py --no-prompt --setup-only` | Install or verify dependencies and assets, skip every key prompt, then exit. |
| `python3 start.py --speech-server --setup-only` | Also install the Apple Silicon MLX service. A supplied shared speech token configures client and server together. Run `./scripts/me3.sh speech` in the server terminal. |

## Environment

Validated development setup: macOS arm64, Python 3.13.6, Node 24.13.0,
Pi coding agent 0.84.2, Pipecat source
`6f777a0ef3bb98163d10d708525a0db21cda5fbf`. The runtime environment is
`.venv313`; the separate MLX service uses Python 3.12.13 in `.speech-venv312`.
Kokoro/Misaki require Python <3.13; setup installs a project-local Python 3.12
with uv when a system Python 3.12 is unavailable.
Install from the repository using `./scripts/setup-macos.sh --speech-server`.
PortAudio is an OS prerequisite for Pipecat local audio; on a Mac without it,
install it using your system package manager before setup. No global Python
packages, provider logins or billing settings are changed by setup.

`requirements-macos.lock.txt` and `requirements-speech-macos.lock.txt` record
installed distributions for this host. They are Mac receipts for runtime Python 3.13 and speech Python 3.12, not
an ARM64-Linux lock. For a matching fresh host, create the corresponding venv,
install its lock with `python -m pip install -r LOCK`, then `pip install -e .`.

## Operator settings

Edit the client’s private `.env` and the speech host’s private `.env.speech-server`. The launcher selects the speech file for the `speech` command and the client file for other commands. Older installations with just `.env` can still start their speech service. On the first speech-server setup, existing speech credentials migrate from `.env` into this mode-0600 file. Subsequent setup runs preserve operator edits. Use `ME3_ENV_FILE=/path/to/profile` to select a specific configuration. The launcher rejects a missing explicit profile. No key values are
printed by `doctor`. A missing provider produces an explicit error, never mock
inference. The default `doctor` reports configuration only; `--pi-rpc` checks
local Pi protocol/model selection for a Pi worker; `--inference` explicitly invokes both selected models.

For a shared Mac running client Kokoro, start the speech host with `ME3_SPEECH_PREWARM=0 ./scripts/me3.sh speech` and the usual host and port arguments. This defers model loading until the first request. The default startup exercises both speech models before listening.

### Native Pi.dev terminal

Run `./scripts/me3.sh agent` from this checkout. The default invocation and `pi` and `course` aliases start the same terminal extension. The old `web` command is retired. Set `ME3_FOREGROUND_PROFILE=pi-fast`, a signed-in Pi catalog provider and an exact model ID. The Mac uses `openai-codex/gpt-6-luna` with explicit reasoning effort none. Worker settings remain independent.

Interactive Pi opens full-duplex voice on startup. The normal profile uses wake and owner verification. The Mac demo launcher explicitly selects trusted-room voice. Set `ME3_PI_VOICE_MODE=off` for a keyboard-first terminal, or set `verified` or `demo` to choose the interactive startup profile. The flag `--me3-voice-mode` overrides this setting. RPC requires an explicit flag for automatic microphone attachment. Print and JSON runs leave audio closed. It communicates over private process pipes. The allowlisted `me3_route` tool receives the original committed operator prompt for delegation or authorized public lookup. Configure `BRAVE_SEARCH_API_KEY` for live lookup. The local terminal owner can also invoke existing controller commands directly, for example `/me3 /revise JOB_ID new requirements` and `/me3 /memory`.

`ME3_PI_STATE` selects the terminal's durable state directory and defaults to `ME3_STATE_DIR`. `ME3_PI_OWNER` selects the trusted terminal owner (default `local-operator`). For a clean conversation store, use `ME3_PI_STATE=.local/conversation`. Each store has its own jobs, artifacts and memory. One terminal owns a state directory at a time. Switching Pi chats closes the old audio session and reattaches the previously enabled voice profile. A manual pause carries across the switch. Quitting the owning terminal shuts down its runtime and marks unfinished jobs interrupted.

The host binds each Pi chat ID and terminal owner to a private directory at `<ME3_PI_STATE>/workfolders/<id>`. Use `/me3 folder` to see its path. `/new` and forks start with an empty folder. Reloading or resuming the same Pi chat reopens its files. Pausing the microphone leaves the folder accessible to typed turns. Worker revisions stay in the supervisor's job store.

| In the main Pi terminal | Result |
| --- | --- |
| `/me3 files` or say “What are my files here?” | Lists visible regular files in this chat. |
| `/me3 save plan.txt = Meet at noon` or say “Save plan dot txt as meet at noon” | Creates a new text file and reports the result. Existing filenames require a new name. |
| Type “Create packing.md with a three-item packing list” | Pi can write a generated draft to that explicitly named file. |
| `/me3 read plan.txt` or say “Read plan dot txt” | Returns the file's text. An owner can also ask a question about a named file. |

The host accepts up to 64 visible regular files in a flat folder and reads or creates UTF-8 text up to 16 KiB per file. File contents requested for inference can reach the configured provider. Hidden files, links, directories and special devices are outside the file tool. Folder access in verified voice requires enrollment as the terminal owner.

For local audio install the Pipecat local transport and the MCP and Kokoro dependencies. Keep Whisper on the configured authenticated speech server. `/me3 voice` requires the normal local verifier, wake phrase and enrollment. Choose `/me3 voice demo` explicitly to trust the local microphone as the terminal owner. Voice connects ASR, TTS and task MCP over a private Unix socket. No browser is required.

The voice widget keeps the latest six turns or speech clauses in memory. Below the Pi input, **Mic** shows the peak level of captured audio in dBFS, updated at most eight times per second. The full-duplex status requires output transport startup and a microphone frame from the same attachment. After three seconds without frames, the status reports a capture stall. Fresh frames restore the listening status. A silent frame shows an empty bar and −∞ dBFS. **Hearing** shows the latest accepted Whisper partial and updates in place. On commit the partial clears and the transcript appears above as **You**. ME3 displays the exact text submitted for synthesis, marks the first PCM received by the output transport, and labels the clause complete, interrupted or failed. The script can publish companion details, such as search sources, in the same view. Mic mute and session end clear the widget. The widget never submits a prompt. Delegated drafts have their own worker widget.

For a headset demo, double-click [ME3 Voice Demo.command](../scripts/ME3%20Voice%20Demo.command), wait for **Full duplex · listening**, and ask “Why does a rainbow have different colors?” While the answer is playing, ask “Actually, what is two plus three?” Watch the old clause change to interrupted and the new question replace its rolling hypothesis. Enter `/me3 duplex` in Pi to release the microphone and speaker. Enter the same command again to resume. **F6** is the keyboard shortcut. On Mac keyboards configured for media keys, use Fn + F6. If you already have a host from an older checkout, finish its active jobs and quit that Pi process before opening the updated terminal.

### Choose the two LLM roles

Choose a foreground row and a worker row independently. The example environment
selects Pi.dev Luna for conversation and a separately configured Pi.dev worker. Each model
ID is the exact value served by its endpoint, including any slashes.

| Foreground conversation | Settings in the client environment |
| --- | --- |
| Direct Qwen | `ME3_FOREGROUND_PROFILE=qwen`, `ME3_FOREGROUND_BASE_URL`, `ME3_FOREGROUND_MODEL`, optional `ME3_FOREGROUND_API_KEY`. Disables thinking with the Qwen chat-template option. |
| Generic OpenAI-compatible endpoint, including a local Mac benchmark model | `ME3_FOREGROUND_PROFILE=compatible`, the same URL, model and optional key. Requires streaming chat completions with final text, an exact model ID on each data record and the SSE completion marker. Configure the server to emit final answer text. |
| OpenRouter Flash-Lite | `ME3_FOREGROUND_PROFILE=openrouter`, `ME3_FOREGROUND_BASE_URL=https://openrouter.ai/api/v1`, `ME3_FOREGROUND_MODEL=google/gemini-2.5-flash-lite`, `ME3_FOREGROUND_PROVIDER=google-ai-studio`, `OPENROUTER_API_KEY`. |
| Local Pi.dev with a reasoning-capable model | `ME3_FOREGROUND_PROFILE=pi-chat`, `ME3_FOREGROUND_PROVIDER` and `ME3_FOREGROUND_MODEL`. Selects the lowest supported reasoning level and speaks only the visible answer. |
| Local Pi.dev conversation (reasoning off) | `ME3_FOREGROUND_PROFILE=pi-fast`, `ME3_FOREGROUND_PROVIDER` and `ME3_FOREGROUND_MODEL` from the signed-in Pi catalog. See the Pi-only example below. |

| Delegated worker inference | Settings in the client environment |
| --- | --- |
| Direct Qwen or generic OpenAI-compatible endpoint | `ME3_HARNESS=direct`, `ME3_WORKER_PROVIDER=qwen` or `compatible`, `ME3_WORKER_BASE_URL`, `ME3_WORKER_MODEL`, optional `ME3_WORKER_API_KEY`. |
| OpenRouter GPT-OSS via Cerebras | `ME3_HARNESS=pi` (default) or `direct`, `ME3_WORKER_PROVIDER=openrouter`, `ME3_WORKER_MODEL=openai/gpt-oss-120b`, `OPENROUTER_API_KEY`. Leave `ME3_WORKER_BASE_URL` empty. Both adapters request medium reasoning and require Cerebras to serve the response. |
| Local Pi.dev with a different catalog provider | `ME3_HARNESS=pi`, `ME3_WORKER_PROVIDER`, `ME3_WORKER_MODEL` and a Pi login or an explicitly forwarded provider key in `ME3_WORKER_API_KEY_ENV`. |

**Other OpenRouter model and provider pairs** use the same `openrouter`
profiles. Set the foreground model ID, its routing slug in
`ME3_FOREGROUND_PROVIDER`, and its exact returned display name in
`ME3_FOREGROUND_PROVIDER_NAME`. For either worker harness, set its model ID,
the slug in `ME3_WORKER_ROUTING_PROVIDER`, and the returned display name in
`ME3_WORKER_ROUTING_PROVIDER_NAME`. Quote display names containing spaces in
the shell environment. The default pairs have built-in serving identities.
Changing a model or routing slug requires a complete explicit pair. The gateway
must support the requested profile parameters. Foreground requires disabled
reasoning and action proposals, while the worker requires medium reasoning.
The Pi worker also requires the exact model in its installed catalog.
`doctor --inference` checks the selected roles against the serving responses.

Set `ME3_FOREGROUND_STOP` when a compatible foreground server needs a literal stop string.

For **Qwen in both roles**, fill these fields in the client’s ignored `.env`.
Replace the example host and model ID with the endpoint and exact ID you serve.
The two roles can use the same endpoint and model. Fill their separate key
fields if the endpoint requires authentication.

```sh
ME3_FOREGROUND_PROFILE=qwen
ME3_FOREGROUND_BASE_URL=http://llm-host:8000/v1
ME3_FOREGROUND_MODEL=Qwen/Qwen3.8-27B
ME3_FOREGROUND_API_KEY=
ME3_HARNESS=direct
ME3_WORKER_PROVIDER=qwen
ME3_WORKER_BASE_URL=http://llm-host:8000/v1
ME3_WORKER_MODEL=Qwen/Qwen3.8-27B
ME3_WORKER_API_KEY=
```

To mix roles, replace only the group you want to change. Keep LLM serving
off the ASR/TTS-only inference host in the two-host deployment. The client
supervises each job, checks revisions, verifies artifacts and controls delivery
for every selection. A direct worker sends one bounded text-completion request
per invocation. The local Pi CLI is needed only for a selected Pi role.
Run `./scripts/me3.sh doctor` to see both selections and
`./scripts/me3.sh doctor --inference` to exercise both accounts or endpoints.

### Historical Mac configuration

| Role | Settings | Expected selection |
| --- | --- | --- |
| Worker | `ME3_HARNESS`, `ME3_PI_BIN`, `ME3_WORKER_PROVIDER`, `ME3_WORKER_MODEL` | Pi; explicit exact Sol ID. November 6 selection: `openai-codex`, `gpt-6.1-sol` (real inference verified after sign-in) |
| Worker auth | `PI_CODING_AGENT_DIR` and Pi `/login`; optional `ME3_WORKER_API_KEY_ENV` | ChatGPT sign-in or an explicitly chosen API provider; no implicit switch |
| Foreground | `ME3_FOREGROUND_PROFILE`, `ME3_FOREGROUND_BASE_URL`, `ME3_FOREGROUND_MODEL`, `ME3_FOREGROUND_API_KEY` | One Qwen or Nemotron profile; exact served ID from that endpoint |
| ASR | `ME3_ASR_BASE_URL`, `ME3_ASR_MODEL`, `ME3_ASR_API_KEY` | `mlx-community/whisper-large-v3-turbo` through the separate MLX service |
| TTS | `ME3_TTS_BASE_URL`, `ME3_TTS_MODEL`, `ME3_TTS_VOICE`, `ME3_TTS_API_KEY` | `mlx-community/Kokoro-82M-bf16`, `af_heart` |
| Speech service | `ME3_SPEECH_SERVER_TOKEN` | Choose your own token; set ASR/TTS keys to match when using the included service |
| Voice identity | `ME3_WAKE_PHRASE`, `ME3_SPEAKER_BASE_URL`, `ME3_SPEAKER_API_KEY` | Explicit phrase and independent authenticated verification service |
| Persistence | `ME3_STATE_DIR` | Stable local directory; single supervisor lock |
| Personal memory (opt-in) | `ME3_MEMORY_ENABLED=1` | Private owner-scoped SQLite text memory; default off; course sessions opt out |

The installed Pi provider documentation supports `/login` for ChatGPT Plus/Pro
under OpenAI Codex, and API-key providers via their own configuration. Run
`./scripts/me3.sh pi`, authenticate yourself, and inspect
`./scripts/me3.sh pi --list-models sol`. The isolated directory is `.local/pi`.
A packaged model catalog entry does not prove account entitlement. Only a
successful `doctor --inference` and a real website job qualify provider access.
An API key for one provider cannot stand in for another provider's subscription.

On November 6 the operator configured `Qwen/Qwen3.8-27B`. Two real provider
checks and a two-turn test through the actual controller passed; receipts are in
`docs/evidence/2026-11-06/d1/`. The endpoint and key remain operator settings in
the ignored `.env`. ME3 sends `chat_template_kwargs.enable_thinking=false` and
rejects reasoning content or a different/missing response model ID. The live
checks observed no reasoning or tool-call deltas; this does not establish audio
latency or benchmark qualification. The controller exposes no LLM-selected tool
execution and adds no third model. After separate Pi sign-in in its isolated
directory, real Sol inference also passed, together with foreground conversation
while a real job ran and retrieval after ending/reopening its session. See
`docs/evidence/2026-11-06/d1/authenticated/`. Foreground and Pi authentication
remain separate. These checks complete D1's model-access/runtime gate; they do
not qualify speech inference or the real website workflow.

## Pi.dev voice and worker profiles

The Mac demo selects `openai-codex/gpt-6-luna` with reasoning off for conversation. Its voice prompt streams short replies and neutral acknowledgments, delegates requested deliverables to the independent worker, and proposes public web lookups. The controller handles ordinary listening cues, validates committed requests and owns all tool execution. Set `BRAVE_SEARCH_API_KEY` in the private client environment for live search.

```sh
# In ignored .env, using an exact model available to your own account:
export ME3_FOREGROUND_PROFILE=pi-fast
export ME3_FOREGROUND_PROVIDER=openai-codex
export ME3_FOREGROUND_MODEL=gpt-6-luna
# Existing worker provider/model remain independently configured.
./scripts/me3.sh pi          # /login in the configured isolated auth directory
./scripts/me3.sh doctor --inference
./scripts/me3.sh console     # Trusted local text demo
./scripts/me3.sh voice       # Requires speech auth and normal ownership settings
```

On Linux the launcher selects installed `.venv-pi`; Mac runtime and separate
speech environments are retained. Foreground uses a separate warm, tool-disabled
RPC process with in-memory history. The host sends confirmed context each turn,
resets the Pi session, requests `off`, and checks both available thinking levels
and actual state before prompting. Unsupported/clamped `off`, observed reasoning,
model changes, tools, provider errors, timeouts and cancellation fail explicitly.
Background Pi jobs are unaffected by foreground cancellation. An optional
`ME3_FOREGROUND_API_KEY_ENV` explicitly forwards a named provider key variable;
otherwise Pi uses the configured `PI_CODING_AGENT_DIR` login. Worker credentials
are not automatically forwarded. Returning to `qwen`/`nemotron` requires its
existing endpoint/model settings; there is no automatic fallback.

For this Luna profile, a bundled Pi extension explicitly sends `reasoning.effort=none` on the provider request. Normal voice requires a configured wake phrase and speaker verifier. The course launcher uses the trusted local demo owner. See [Mac verification](DUPLEX_STATUS.md) for the measured software path.

## Local personalized memory

Set `ME3_MEMORY_ENABLED=1` in the private `.env` and retain the same
`ME3_STATE_DIR` and trusted owner label across launches. Conversations then
survive ordinary session end/restart; explicit facts and project notes can
personalize foreground answers and relevant worker requests. Memory commands
include `/remember KEY = VALUE`, `/project NAME = DETAILS`, `/recall QUERY`,
`/forget KEY`, and `/memory on`/`off`/`clear`. Voice supports “remember that …”
and “what do you remember about me?” after ownership verification.

This adds no dependencies, inference role or worker permissions. It retains
bounded text, not audio; course benchmark sessions opt out. The database is
local, but retrieved text can be sent to the configured inference provider.
See [MEMORY.md](MEMORY.md) for limits, owner binding, single-session task examples,
provider-independent commands and the scope of deletion. Normal voice still
requires the existing speech authentication and ownership gates below.

## Separate speech service

The November 7 checkout has the exact ASR/TTS IDs and matching private local
speech keys configured in ignored `.env`. On a fresh installation choose one
local token and set `ME3_SPEECH_SERVER_TOKEN`, `ME3_ASR_API_KEY` and
`ME3_TTS_API_KEY` to that same value. These authenticate the local service;
they are separate from foreground Qwen and Pi provider authentication.

First run the bounded real-model check:

```sh
./scripts/me3.sh speech --check --output .local/voice-check.wav
```

It generates “Hello. The voice system is ready.” with the exact Kokoro model
and voice, resamples the generated audio for Whisper, and requires the known
transcript before reporting success. The optional output is synthetic mono
PCM16 WAV at 24kHz. No microphone is opened. The check has a 90-second deadline,
kills/reaps its process group on failure and caps its report at 64KiB.

Then start the persistent service:

```sh
./scripts/me3.sh speech --host 127.0.0.1 --port 8002
```

The service warms and checks both models before listening. Its parent process
enforces a startup deadline and terminates the native model process on stop;
Ctrl+C or SIGTERM also cleans up an in-flight native inference. Wait for the
listening banner before connecting a voice client. A successful model catalog
alone is not a scored speech/ownership/acoustic qualification.

The service exposes authenticated `GET /v1/models`,
`POST /v1/audio/transcriptions` (multipart WAV PCM16/16kHz mono, <=16s), and
`POST /v1/audio/speech` (raw PCM16/24kHz mono). ASR supplies word timestamps;
the controller's rolling snapshots attach session/turn/revision timing. MLX
imports occur only in this process; the Pi runtime makes authenticated HTTP
inference calls. LAN endpoints require keys. Deliberately select a LAN bind
address if using a Pi; never expose this service as a public deployment.

The current selected Turbo path reuses byte-identical encoder features within
one native request and releases the memo on success/failure. Automatic language
detection first uses the decoder's full-context mel. At confidence >=0.95 its
features can serve decoding/alignment; lower confidence uses the installed
detector's original padding/input without evicting the decode memo. No language
is forced. High-confidence language padding is a changed heuristic, not proof
of universal equivalence. Twenty generated development pairs retained identical
text/language/word fields; broader multilingual quality remains unqualified.
Seventeen warm ordinary pairs averaged 1.824s -> 0.978s, separately from the
two ambiguous pairs and cold observation. Selected weights and real timestamps
remain fixed. Capture reuse still requires identical current-generation PCM
and final turn approval. No new API settings or dependencies are needed.
See [the current evidence](evidence/2026-11-07/realistic-targets/README.md) and
[canonical ME3 measurements](BENCHMARK.md) for clocks and unpassed gates.

Kokoro requires `misaki[en]`; this dependency is included. The first model use
can download weights. Existing small Whisper weights do not satisfy the
large-v3-turbo selection and are never used as fallback.

Primary API references:
[MLX Whisper](https://github.com/ml-explore/mlx-examples/tree/main/whisper),
[Kokoro MLX](https://github.com/Neywa-Labs/mlx-audio/blob/main/docs/models/tts/kokoro.md).

## Ownership verifier contract and remaining implementation boundary

Live ownership mode requires an independent service, not an inference from
Silero/SmartTurn. No speaker/overlap/addressee engine is bundled or claimed
qualified by the HTTP adapter. Configure an actual service before voice use:

- `POST BASE/enroll`: `pcm16_16000` (base64, >=2s); returns `clean: true` and
  `mixed: false` only for an appropriate reference.
- `POST BASE/verify`: `reference_pcm16_16000`, `query_pcm16_16000`, `text`;
  returns `match`, `mixed`, `addressed` booleans from independent analysis.
- Both require `Authorization: Bearer TOKEN`. Unknown/missing overlap or
  addressee evidence fails closed. The service must not retain reference/query
  audio. ME3 keeps only the session reference in memory and erases it on close.

Wake opens a candidate. The operator must deliberately arm `/enroll OWNER` in
the console; the next complete clean enrollment sample may establish ownership.
Other wakes cannot steal the session. Owner labels are trusted local-operator
bindings, not strong authentication for sensitive actions. Unseen/replayed/mixed
speaker qualification remains required. `--voice` fails explicitly when this
service/wake configuration is absent. Do not turn a course ownership bypass into
an end-to-end ownership claim.

Current audio defaults to a headphone baseline. Set `ME3_AUDIO_MODE=speakerphone`
to enable WebRTC AEC3 before VAD, using rate-converted actual transport playback
as the reference. `ME3_AEC_DELAY_MS` is an explicit device-delay hint. The DSP
adapter is software-smoke-tested; physical echo/double-talk is unqualified.
Licensed Krisp interruption prediction is not implemented/qualified. Provisional VAD
pauses preserve unplayed PCM; accepted backchannels resume it; confirmed turns
invalidate obsolete output. An ended VAD capture is distinct from a semantic
commit. The finite English acknowledgement baseline can resolve only the floor
for an owner-verified, wholly affirmative ended capture with no prior non-ack
hypothesis. It requires existing transport-observed audio and guards both
pending and currently delivered questions. It resumes retained PCM without a
request, tool, approval, job cancellation or fabricated ASR-final mark. Unknown
or non-acknowledgement hypotheses remain held. ASR uses bounded whole-turn windows, stable
prefix reconciliation and SmartTurn readiness. Inputs longer than 16 seconds
are explicitly discarded rather than executing a fragment. Cached autonomous
Kokoro backchannels and long-dictation stitching remain unpassed requirements.
Transport receipts are whole-clause software write receipts, not acoustic proof
or word-aligned heard-prefix tracking. There is no claim that all specification
acceptance criteria are finished.

## Website demonstration

```text
/site build a responsive portfolio with an about section
/jobs
/status JOB_ID
/result JOB_ID
/revise JOB_ID change the accent color to blue
/preview JOB_ID
/focus JOB_ID
Tell me about that design
 go back
/end
/start local-operator
```

Pi persists a session per job and awaits `agent_settled`, after a new assistant
message, before requesting final text. Worker tools/extensions/skills/templates
and context-file discovery are disabled. The host accepts <=32 static files,
<=1MiB JSON, safe relative paths, HTML/CSS/JS/SVG/text; no package.json or arbitrary
build scripts. A trusted Node syntax check, viewport check and file hash receipt
must pass before completion. This verifies a static build, not browser behavior.
Preview is explicit, loopback-only, read-only, CSP-restricted and current-revision
checked. Revisions close old previews. Cancellation preserves already-saved files
and reports that fact. Public deployment is not authorized by a preview request.

## Reproduce checks

```sh
.venv313/bin/python -m unittest discover -s tests -v
.venv313/bin/python -m me3.duplex_demo
.venv313/bin/python -m compileall -q me3 tests integrations
./scripts/me3.sh doctor --pi-rpc --audio
# After credentials/endpoints are configured:
./scripts/me3.sh doctor --inference
```

## Course benchmark

The latest tested copy is `.local/fd-benchmark-20261107` at
`57eaddbc188ce9a19b8fd002b575f703426956f4`. The older
`.local/fd-benchmark` at `106ac8e543a5fd996e254a87e69fa101bfd27a42` is preserved.
The scorer is unchanged. The two earlier continuous-session runs completed
40 queue items / 44 recordings each, scored with real evaluation ASR and Praat.
Use the canonical ME3 runner, complete official dataset and original scorer for
benchmark evidence. Native profiles, provider probes and control simulations
are separate development checks.
See [results and limits](BENCHMARK.md) and
[the evidence](evidence/2026-11-07/course-benchmark/README.md).

For a **fresh benchmark copy only**, from the project root (the current copy
is already installed and has its verified dataset):

```sh
git clone https://github.com/trueshotjames/ai231-me3-full-duplex-benchmarking.git \
  .local/fd-benchmark-20261107
git -C .local/fd-benchmark-20261107 checkout --detach \
  57eaddbc188ce9a19b8fd002b575f703426956f4
.speech-venv312/bin/python -m venv .local/fd-benchmark-20261107/.venv
.local/fd-benchmark-20261107/.venv/bin/python -m pip install \
  -r .local/fd-benchmark-20261107/requirements.txt \
  -r .local/fd-benchmark-20261107/requirements-score.txt psutil==7.2.2
.venv313/bin/python -m pip install psutil==7.2.2
.local/fd-benchmark-20261107/.venv/bin/python \
  .local/fd-benchmark-20261107/tools/fetch_datasets.py
```

The official fetch verifies the release checksum. Its scoring ASR is
`Systran/faster-whisper-small`, CPU int8, separate from the agent's exact MLX
Whisper model. The first score downloads those public evaluation weights;
the measured run used the downloaded cache with `HF_HUB_OFFLINE=1`.
No judge was selected and UTMOS was not installed; those are unscored gates.

Start `./scripts/me3.sh speech` in one terminal and wait for its listening
banner. In another terminal at the project root, the following uses the official
assistant/reset hooks to give every recording a fresh local runtime. The wrapper
owns only its benchmark child; ordinary `/end` and `/mute` retain delegated work.
Its control/log instance directories must be new. Create the log parent only:

```sh
set -a
. ./.env
set +a
me3_project="$PWD"
me3_python="$me3_project/.venv313/bin/python"
me3_bench="$me3_project/.local/fd-benchmark-20261107"
me3_instance="me3-mac-$(date -u +%Y%m%dT%H%M%S)-$$"
me3_control="/tmp/$me3_instance"
me3_logs="$me3_project/.local/qualification/$me3_instance"
mkdir -p "$me3_project/.local/qualification"
export FDBENCH_PROJECT="$me3_project"
export FDBENCH_ENTRY="$me3_project/integrations/fdbench_entry.py"
export FDBENCH_ASSISTANT_PYTHON="$me3_python"
export ME3_TTS_BACKEND=server  # Historical MLX Kokoro reproduction.
export ME3_BENCHMARK_PROFILE=course

me3_assistant_cmd=$(
  "$me3_python" -c 'import shlex,sys; print(shlex.join(sys.argv[1:]))' \
    "$me3_python" "$me3_project/integrations/benchmark_control.py" serve \
    --control-dir "$me3_control" --instance "$me3_instance" \
    --project "$me3_project" --launcher "$me3_bench/launch_assistant.py" \
    --python "$me3_python" --log-root "$me3_logs"
)
me3_reset_cmd=$(
  "$me3_python" -c 'import shlex,sys; print(shlex.join(sys.argv[1:]))' \
    "$me3_python" "$me3_project/integrations/benchmark_control.py" reset \
    --control-dir "$me3_control" --instance "$me3_instance"
)
"$me3_python" "$me3_bench/launch_assistant.py" --check
cd "$me3_bench"
.venv/bin/python -m fdbench run --student me3-local --rounds 3 \
  --phrases 10 --runs 3 --seed 231 --gap 6 --connect direct --where local \
  --judge-provider none --no-score --yes --recordings r --no-live \
  --assistant-cmd "$me3_assistant_cmd" --reset-cmd "$me3_reset_cmd"
# Use the run directory printed above for a new measurement.
.venv/bin/python -m fdbench score runs/me3-local/RUN_ID \
  --judge-provider none --no-utmos --asr-model small
```

Direct feed opens no microphone or speaker. The course profile globally
bypasses ownership; `ownership` enables it. No scenario labels are read by the
agent. The wrapper resets between recordings, including clean twins; a
six-second silence gap alone does not reset conversation or incomplete capture.
Three complete rounds plus ten phrases repeated three times schedule 60 queue
items and 72 recording variants with the complete official dataset. Retain
missing replies, errors and overlaps not played in the reported denominators.
Small per-stratum samples remain insufficient for a reliable p95, and content
labels need an explicitly configured judge.
The launcher `READY` result alone is only an import/rate contract check.

For pulling this branch and preparing a Pi, follow the
[Raspberry Pi testing procedure](RASPBERRY_PI_TESTING.md). It uses explicit
portable-runtime paths and the verified Pi CLI package; Mac locks and MLX are
not Pi installation recipes. ARM installation, actual audio, idle/busy and LAN
failure tests, echo/double-talk and the 30-minute resource/dropout soak remain
target-hardware gates. The procedure has not been executed on a Pi here.
