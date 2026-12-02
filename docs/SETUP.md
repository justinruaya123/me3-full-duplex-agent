# Reproducible setup and qualification

## ME4 replacement

From the checkout, run `python beemo/setup.py` on Windows. Setup uses stable
Rust/Cargo with a working native linker, Git, uv and npm. The first run builds
`.local/bmod-target/release/bmod.exe`. Subsequent launches can use that binary
directly. On this machine the checkout has a Rustup Windows GNU override.

```powershell
$bmod = '.\.local\bmod-target\release\bmod.exe'
& $bmod doctor
& $bmod window
& $bmod ask '/files What does the CNN receptive-field diagram show?'
& $bmod --profile live doctor
& $bmod live-smoke
```

The default window opens with the microphone off. Select a microphone in
Settings, then click the mic button. The console also accepts typed turns.
In Pi.dev, enter `/beemo` to open the installed graphical launcher. The
project's Pi extension includes the command. An already running Pi client
may need `/reload` to discover a newly installed command extension.
On macOS, `python3 start.py` installs this launcher and opens the same
frontend. [Mac setup](#one-command-mac-setup)
Beemo watches the managed project folder during a session. Use `/browse` to
list it, `/browse CS 138` to inspect a course, or `/files <question>` to ask
about a source. Natural requests such as “What does the textbook say about
the stability condition?” also require supporting evidence. A named file,
course or year narrows the search. The 2026 theory branch remains the default
for an otherwise unqualified lecture question when present. Use
`courses/<course-code>/slides` and `courses/<course-code>/reference` for
comparisons. A missing branch, changed source, timeout or ambiguous follow-up
produces a clarification or status message.

Files shows the excerpts selected for the turn with their source locations.
In the interactive console, enter `/select S1` using an ID from the current
packet to refer to that source on the next turn. A fully completed cascaded
PCM segment can also establish spoken context. For an interrupted segment,
name the document or select its source. Public lookup still requires its own
standalone query or explicit public clause, such as “Explain the CNN slide
and search the web for convolutional receptive fields.”

### Install and check managed document retrieval

Use the Python environment selected by the launcher (`ME3_PYTHON` overrides
its default). From the checkout, install the reader and embedding extras and
run the explicit model setup command. PDF and image OCR uses local Tesseract
with English data.

```sh
python -m pip install -e '.[context,file-embeddings]'
python beemo/setup.py --install-rag-model .local/files-model
```

The installer verifies an existing directory against the pinned revision,
sizes and SHA-256 values. For a new installation it stages the model and
tokenizer under the destination's parent, verifies both and publishes the
directory together. To replace a damaged installation, use a fresh directory
and select it with `ME4_FILES_MODEL_DIR`. During intake and queries the host
opens local assets. [Model lock](../models.lock.json)

Create `files/` or set `ME4_FILES_DIR` to an existing project folder.
`ME4_FILES_CACHE` selects the private cache and defaults to
`.local/files-index/`. On POSIX, an existing cache directory must have mode
0700. Add source documents and open Beemo. Files reports indexed and skipped
counts. The managed aggregate input and extracted-text limit is 128 MiB.
The watcher skips hidden entries, symlinks, unsupported formats and unreadable
files. Without a managed folder, an explicitly selected older lecture
collection continues to use `ME3_LECTURE_SOURCE` and `ME3_LECTURE_CACHE`.

Run the document doctor after intake publishes the index. This command works
with the same binary and environment used for `window` or `console`.

```sh
.local/bmod-target/release/bmod doctor --rag
```

On Windows, use `& $bmod doctor --rag` with the path above. The JSON report
includes expected asset hashes, verification status, encoder/index fingerprint,
dimensions, tokenizer limit, CPU execution provider availability, effective
threads and deadlines, linked SQLite version and index compatibility. It exits
successfully when the required runtime, verified assets and compatible managed
index are available. The reported cold state applies to the fresh doctor
process. The live query worker warms its model independently.

### Resource, provider and trace settings

| Operator setting | Default | Effect |
| --- | --- | --- |
| `ME4_RAG_ONNX_THREADS` | `1` | Intra-op CPU threads. `2` is the supported comparison setting. Execution is sequential, inter-op threads are fixed at one and spinning is disabled. |
| `ME4_RAG_TEXT_DEADLINE_MS` | `250` | Total milliseconds available to local text phases, including queueing and final verification. Range 1–10,000. |
| `ME4_RAG_VISUAL_DEADLINE_MS` | `750` | Equivalent local budget for visual requests. Range 1–10,000. Foreground-provider generation runs outside these local budgets. |
| `ME4_RAG_MODEL_EVIDENCE` | Unset | The default composer reads verified excerpts locally. Setting `1` permits the configured foreground to receive the question, resolved query, selected source text and attached page images for document answers. |
| `ME4_RAG_TRACE` | Unset | Set `1` to write correlated JSON stage events to backend stderr. Records contain a hashed turn identifier, revision, stage, monotonic time and optional durations or counts. |
| `ME4_LIVE_DOCUMENT_MODE` | `0` | Set `1` for a native Live document session that suppresses provider output audio and transcript from startup. Document results appear locally in Files and the console. |

Managed intake uses one OCR worker and yields between batches during active
speech, playback and foreground reasoning. The query worker admits one active
request and one replaceable pending request. Revocation releases the caller
immediately. The supervisor allows 50 ms for cooperative cleanup, then
terminates and reaps a stuck worker. A replacement query can time out while
the new process warms. The dense cache holds one generation under its 32 MiB
limit and streams larger collections from SQLite. The Files panel’s branch
and preview readers remain independent.

Visual interpretation requires the explicit model-evidence setting, an
image-capable foreground and a verified page image. The default text path
can quote and label OCR text. A model request for an anchored reread gets
one refinement within the remaining local budget. A document answer remains
subject to source, scope and grounded-record checks on either path.

Ordinary native Live sessions clear buffered output when the adapter recognizes
a document request. Native audio lacks a per-response playback identity, so
audio can arrive before ordinary mode recognizes the request. For a session
that must suppress native output from its first frame, set
`ME4_LIVE_DOCUMENT_MODE=1` before launching `--profile live`. Microphone input
still uses the selected Live service. Spoken automatic delegation still
requires the configured verifier. Type the question locally if delegation is
unavailable. Use the cascaded profile for grounded speech. To resume ordinary
native audio after a recognized document request in mode `0`, reopen the
microphone. After strict mode, restart with the setting cleared or set to `0`.

### Migrate or roll back a managed index

The new layout fingerprints tokenizer/model settings, extraction and chunking.
Managed intake rebuilds an incompatible hybrid index in a private staging
database. Publication follows source checks and SQLite validation. Readers
can continue using the prior complete generation while the writer builds.

To retain a rollback copy, stop the watcher and choose a **new private cache
directory**. From the checkout, for the default project and model locations,
prebuild into the new cache using the launcher's Python environment.

```sh
python -m integrations.me4.files_intake files .local/files-index-rag .local/files-model
```

Set `ME4_FILES_CACHE=.local/files-index-rag` in the launch environment, run
`bmod doctor --rag` with the installed binary, then reopen the window. To roll
back, stop Beemo and relaunch the prior checkout and binary with the previous
`ME4_FILES_CACHE`. Keep its private cache and the operator environment
available. Select the evidence again after switching generation. The Pi 5
procedure includes a 30-minute concurrent qualification runner.
[Pi testing](RASPBERRY_PI_TESTING.md#beemo-local-document-worker-on-pi-5) ·
[Architecture D6 and decision R14](ARCHITECTURE_REVIEW.md#voice-first-grounding)

### Jobs and voice profiles

Use `/task <brief>` or say “Delegate a task: …” to start a local draft.
`/jobs` lists jobs, `/read <id>` displays the result, and `/cancel <id>`
cancels that job. A new conversational turn leaves the draft running. Close
the console with `/quit`. The supervisor records interrupted jobs on shutdown.

The launcher reads `.env` or `ME3_ENV_FILE`; process environment values take
precedence. It maps transferred macOS Pi paths to the bundled Windows CLI and
local Pi login directory. The configured foreground role stays independent
of `ME3_HARNESS`. For example, the following selects the installed Hermes
worker with an explicit OpenAI API destination and the existing credential
name. Use a model enabled on your account.

```powershell
$env:ME3_MODEL = 'gpt-6-luna'
$env:ME3_MODEL_PROVIDER = 'openai'
$env:ME3_MODEL_BASE_URL = 'https://api.openai.com/v1'
$env:ME3_HERMES_API_KEY_ENV = 'OPENAI_API_KEY'
& $bmod --harness hermes doctor
& $bmod --harness hermes window
```

On Windows the adapter can read the Hermes installation's selected Python
environment. Set `ME3_HERMES_ROOT` and `ME3_HERMES_PYTHON` for an explicit
checkout and interpreter. The supported source revisions and transport
boundaries are in [provider contracts](PROVIDER_CONTRACTS.md).

Set `ME3_FOREGROUND_PROFILE=responses`, `ME3_FOREGROUND_MODEL` and
`ME3_FOREGROUND_THINKING=none` to select hosted Responses. A configured
Pi or compatible foreground continues to use its existing settings. To use
native GPT-Live, launch with `--profile live` or enter `/profile live` in the
console. A switch checks the new configuration, closes the old media session
and clears its history. `/profile cascaded` restores Beemo speech. For automatic
Live delegation, configure authenticated Whisper and the client-loopback
[speaker verifier and wake phrase](#ownership-verifier-contract-and-remaining-implementation-boundary).
Open the microphone, say the wake phrase, choose **Enroll speaker** in Beemo
Settings, and speak a second clean sample. This establishes the speaker for
the current microphone session. Live can then route an authorized turn to Pi
automatically. Settings shows when delegation setup is missing. Ordinary Live
conversation and typed backend requests remain available then. `live-smoke`
opens and closes the provider session with no media.

If Live requests a handoff before speaker verification is configured, Beemo
shows the reason in Console and Agents. A typed `/task <brief>` uses the
graphical session's local worker directly. Agents shows the job state, live
Pi draft text, and a completed result excerpt. Opening Agents leaves existing
work running.

Pi runs as a local inference worker. The host authorizes workspace operations
and owns all external actions. Provision native packages and device access
during operator setup. Runtime requests cannot elevate through sudo, change
system permissions, or give Pi an unrestricted shell.

Use `python beemo/setup.py --legacy` to return to the previous Pi terminal.
Its benchmark, commands and tool set are described below. ME4 and the legacy
terminal share the desktop window lock; close the active window before changing
launchers. Qualification results are in [the Windows baseline](BASELINE.md).

## Native Windows Beemo

Use Windows with Git, uv, npm and Chrome or Edge. The installer uses uv to
provision Python 3.13 and installs Node 24.13.0 locally. From this checkout:

```powershell
python beemo/setup.py --setup-only
python beemo/setup.py
python beemo/benchmark.py
```

The Windows runtime source is in `beemo/runtime`. Setup installs it under
`.local/bmo-windows`, restores both npm packages from their lockfiles,
downloads and checks the pinned Piper ONNX model and configuration, and
bakes the local voice cues. The pinned Pipecat package supplies the Silero
and SmartTurn models. Setup reuses a verified installation and preserves the
operator profile, microphone choice, jobs and private `.env`. Sign in with
`/login` in the Pi console when using a fresh Pi profile. Configure the
Deepgram key in the client `.env` for speech input.

A new installation selects the eight public lecture PDFs. The loader checks
their SHA-256 hashes. An existing `ME3_LECTURE_SOURCE` selects the operator's
collection. Set it to an empty value to detach it. Run
`python beemo/setup.py --setup-only --reindex` after changing the attached
files. Existing indexes retain their OCR. Fresh indexes use English Tesseract
when installed. Without it, the eight example PDFs reuse bundled page OCR
matched by original file SHA-256. Other documents use native text. The
bundled OCR contains search terms from the working index. At answer time
Beemo reopens the original PDF to obtain the page image.

The Files tab streams updates from the current window. Hover over a folder,
zoom into it, or use a folder button and the right arrow key. The path above
the tree takes you back. Hover or focus a file to preview it. Highlighted
branches contain document inputs from the current request. The context pane
shows reader requests in order, including the supplied file, excerpt, page
or line range and a verified preview of each page image. The voice agent's
document input appears under those requests.

The default benchmark checks local routing and retrieves the expected CNN and
Transformer pages from the example index. `--live` uses the configured Pi
foreground for a typed question. `--browser` uses headless Chrome with a
temporary window and a real typed Pi turn, renders the supplied page, and
checks desktop and mobile layouts. Both live options use the public lecture
fixture and keep the microphone closed. `--full` also runs checkout-wide
Python discovery. Each option reports its own failures.

## Local document retrieval

From the checkout, install the optional Python readers in the environment used by
ME3. Install Tesseract with English language data on the indexing machine.

```sh
python -m pip install -e '.[context,web]'
# macOS
brew install tesseract
# Debian, Ubuntu or Raspberry Pi OS
# sudo apt-get install tesseract-ocr tesseract-ocr-eng
```

Place documents in `context/`, then use the same Python environment to run:

```sh
python -m me3.context index
python -m me3.context status
python -m me3.context search "your question"
python -m me3.context ask "your question"
```

The launcher equivalents are `./scripts/me3.sh context …` for the project folder
and `./scripts/me3.sh files index /path/to/collection` for a selected file,
directory or ZIP. In the native Pi agent terminal (`./scripts/me3.sh agent`),
type `/me3 context QUESTION` to use the project index. Search runs locally.
An explicit `ask` or typed context question sends the selected excerpts and
original page images to the configured foreground. Visual answers require an
image-capable foreground.

PDF indexing recognizes English text on every page, including tables, diagrams
and scans. `status` reports the number of pages processed as `ocr_pages`.
`index --no-ocr` explicitly selects the faster native-text path. Existing indexes
remain readable. Rebuild once to enable OCR on an older collection. A failed
OCR refresh preserves the last successful index. A successful refresh assigns
new citation IDs. The index and operator documents stay on the local machine.
On a new computer, copy your own documents into `context/` and index them there.

Use `ask --file notes.pdf --page 3 "Explain the table"` to select a page directly.
`--literal` searches exact substrings in original text. OCR terms help locate a
page. Substantive visual claims cite the original file, page and bounding box.
Ordinary text claims cite original quotations and lines.

For hybrid parent retrieval, configure `OPENAI_API_KEY` in the client’s private
`.env`. The launcher loads that file. Indexing with `--hybrid` sends the selected
collection’s passage text, filenames and OCR/caption text to OpenAI. Searching
with `--hybrid` sends the question parts to the same text embedding model.
Plain search continues to use local BM25 on either kind of index.

```sh
ME3_OCR_TIMEOUT_SECONDS=180 ./scripts/me3.sh files index LE3/corpus --hybrid
./scripts/me3.sh files search LE3/corpus --hybrid "Which slide shows the generator training graph?"
./scripts/me3.sh files ask LE3/corpus --hybrid "Explain the arrows in the generator training graph."
```

The same flag works with `context index`, `context search`, `context prompt`
and `context ask`. Each hybrid rebuild embeds the selected collection again.
Reusing the completed index for a search embeds only the question.
Tesseract has a 30-second deadline per page by default. For dense figures,
`ME3_OCR_TIMEOUT_SECONDS` accepts an integer from 1 to 300 seconds.

For new setups, follow the [November 18 two-host deployment](DEPLOYMENT_2026-11-18.md). The earlier Mac profile below uses `ME3_TTS_BACKEND=server` for historical comparisons.

### Add an extracted lecture folder to the built-in Pi in BMO

Run these commands in the ME3 checkout with the context extra and English
Tesseract installed. The loader retrieves the eight pinned public lecture and
guide PDFs for the example. To use your own extracted folder, skip the loader
and use that folder's path in both remaining commands.

```sh
python3 docs/evidence/2026-12-01-lecture/load.py .local/lecture-source
./scripts/me3.sh files index .local/lecture-source
./scripts/bmo-lectures.sh .local/lecture-source --terminal
```

Type “CNN receptive field, what's with the orange dots?” or “Make me a
website about the different neural nets.” The existing Pi gains a
`lecture_material` tool alongside its normal tools. Local matching sends a
boolean hint to Pi before it chooses a tool. Public queries use BMO’s
existing Brave tool and its topic checks. To combine both, try “Use my CNN
lecture slides to explain convolution; also search the web for PyTorch Conv2d
documentation.” Only the separate public subject is authorized for Brave.
The configured image-capable foreground receives the selected excerpts and
original page images. The final text pairs each checked claim with its source
path and page or lines. Mixed answers list the URLs returned by the public
search below the lecture evidence. The voice host reads the brief answer
and keeps source locations on screen. A static course summary sheet returns the
absolute path to a private, self-contained HTML file under
`.local/lecture-artifacts/`. Open the file in a browser to read its cited
claims and the full original page. Expand **Inspect cited detail** below a
figure to check the cited crop. The caption gives the path inside the selected folder and
the one-based page number for opening the original document.

For an interactive lecture build, try “Create a 3D Transformer visualization
from the attached lecture slides.” Beemo returns a job ID. You can close the
submitting session immediately. In ME4, use `bmod ask "/jobs"` in a fresh
terminal, then `bmod ask "/read JOB_ID"` to get the local HTML path.
In native Pi, resume the original chat and open Agents. **View slide** opens
the cited page embedded in the site. The verified ZIP is beside the site's
directory in the job revision.

The launcher uses an installed BMO checkout that contains
`integrations/voicechat/start.sh`. It recognizes this checkout or the linked
`hermes/bmo-combined-source` worktree. Elsewhere set `ME3_BMO_ROOT` to your
installed BMO root. Use `ME3_LECTURE_PYTHON` for a nondefault client Python.
Use `ME3_LECTURE_CACHE` when the collection was indexed in a custom directory.
For one text-only request, append `--no-session --print "your question"` to
the terminal command. In an interactive BMO terminal, `/me3 duplex` uses the
configured live speech path. BMO commits a microphone transcript before the
lecture tool can use it. The same tools are available in the standard BMO launcher when its client
`.env` sets `ME3_LECTURE_SOURCE` to the indexed folder. A relative path
resolves in the ME3 client checkout. Remove this setting or launch with an
empty `ME3_LECTURE_SOURCE` to leave the collection unattached. The explicit
folder passed to `bmo-lectures.sh` takes precedence.

For a BMO checkout that predates the lecture hook, apply the small
[launcher and lookup adapter](../integrations/bmo-lecture-hooks.patch) to that
checkout once. From the ME3 client root, with `ME3_BMO_ROOT` set, run
`git -C "$ME3_BMO_ROOT" apply --check "$PWD/integrations/bmo-lecture-hooks.patch"`,
then the same command without `--check`. The BMO worktree installed on this
Mac already has the hook.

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

Run `python3 start.py` in the checkout. It installs the client dependencies,
pinned Pi.dev CLI, Chromium for website verification, Beemo's frontend
assets and the Rust session controller. It verifies the pinned local Kokoro
bundle when configured. The installer uses Homebrew for missing Git, GitHub
CLI, Python 3.13, Node/npm, pkg-config, PortAudio or Rust/Cargo. A Mac with
these prerequisites can run without Homebrew.

The default launch reuses the existing private `.env` or `ME3_ENV_FILE` and
opens a graphical Beemo window with the microphone off. The Mac window uses
the Live profile unless you set `ME4_FRONTEND` in that environment. After
installation, `/beemo` inside Pi.dev opens the same graphical launcher.
Use `python3 scripts/setup.py` to update credentials. Its hidden prompts
preserve a value when you press Enter. Pi account login is available through
`/login` in Pi.dev.

| Command | Result |
| --- | --- |
| `python3 start.py` | Set up the client and open the graphical Beemo window with the microphone off. |
| `python3 start.py --setup-only` | Run the hidden key wizard and install the client, then exit with the microphone closed. |
| `python3 scripts/setup.py` | Run the same key wizard on its own. Enter keeps a saved value or skips an unused key. |
| `python3 start.py --demo` | Open Pi with trusted-room voice, using the configured Whisper endpoint. |
| `python3 start.py --no-prompt --setup-only` | Install or verify dependencies and assets, skip every key prompt, then exit. |
| `python3 start.py --speech-server --setup-only` | Also install the Apple Silicon MLX service. A supplied shared speech token configures client and server together. Run `./scripts/me3.sh speech` in the server terminal. |

## GPT-Live 1.1 prototype

Install the optional Live dependencies into the existing ME3 checkout. Keep
`OPENAI_API_KEY` in the private shell environment or client `.env`. Use an
OpenAI project key with access to `gpt-live-1.1`.

```sh
.venv313/bin/python -m pip install -e '.[live]'
./scripts/me3.sh agent --me3-voice-mode off
```

In Pi, enter `/me3 voice live`. You can also launch with
`./scripts/me3.sh agent --me3-voice-mode live`. F6 pauses and resumes the
selected mode. This prototype treats the microphone as the owner and sends
its continuous audio to OpenAI while attached. ME3 still uses the configured
recognizer and SmartTurn for committed requests, Pi.dev for reasoning and jobs,
and Brave for public lookups. The configured synthesizer reads verified
backend replies through the same local playback lane as GPT-Live. Voice
repository and prototype operations remain available through the existing
owner-verified profile.

Run the matched software transport comparison with both modes selected by
default. The runner generates each input clip once and feeds the same PCM to
both modes. It checks “yeah”, “mm-hmm”, and a spoken correction in fresh
sessions and records overlap eligibility, old and new playback contexts, and
the time of the host's stop decision. Use `--backend chained` for the baseline
by itself or `--case correction` to compare only the correction.

```sh
(
  set -a
  source .env
  set +a
  .venv313/bin/python -m integrations.gpt_live_overlap --output .local/live-overlap-01
)
```

The JSON report measures PCM at the software sink. Test physical barge-in with
the same headset and prompts in each mode. The Pi transcript shown for the
prototype is the locally accepted user text. Provider audio fragments lack a
per-response identity on the primary WebSocket, so ME3 clears its queued audio
and waits for an observed quiet boundary after a correction.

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

## Brave search history in the Pi voice session

The project Pi launcher enables `web_lookup` and `recall_web_search`. Say “What did we find about that on November 21?” for a dated receipt, or “Check it again with Brave” to refresh. Dates used for recall refer to the client’s local calendar day. Publication dates and page dates come from Brave when available. Each new session starts with an empty in-memory database and needs no additional configuration.

## Operator settings

Edit the ignored `.env`, then use `scripts/me3.sh` to load it. No key values are
printed by `doctor`. A missing provider produces an explicit error, never mock
inference. The default `doctor` reports configuration only; `--pi-rpc` checks
local Pi protocol/model selection; `--inference` explicitly invokes models.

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

## Explicit Pi-only LLM demo profile (November 7)

Operator-selected `pi-fast` replaces Qwen/Nemotron foreground inference for a
Pi-agent-only LLM demo. It does not move ASR/TTS onto the Raspberry Pi. Microphone,
speaker, foreground control, durable jobs and both Pi harness processes remain
local; the Mac still serves speech inference. Provider LLM inference still uses
the selected account, not local Raspberry Pi model weights.

```sh
# In ignored .env, using an exact model available to your own account:
export ME3_FOREGROUND_PROFILE=pi-fast
export ME3_FOREGROUND_PROVIDER=openai-codex
export ME3_FOREGROUND_MODEL=gpt-6.1-sol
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

Streaming and reasoning-off are configuration features, **not a realtime latency
guarantee**. Current hardware/provider smoke is blocked by an empty isolated auth
store. The separately configured Mac speech token was rejected with HTTP 401.
Normal voice also requires wake and independent speaker-verifier configuration;
this profile does not bypass ownership or qualify physical audio/AEC.

## Local personalized memory

Memory defaults to on. Retain the same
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

Choose a wake phrase long enough to yield at least two seconds of usable audio.
The client checks the committed wake recording with the verifier's `/enroll`
quality check and holds one clean candidate in memory. Type `/me3 enroll OWNER`
in Pi (or `/enroll OWNER` in the console), then speak another clean sample of
at least two seconds. The client calls `/verify` with that enrollment sample
as the reference and the original wake as the query. A positive speaker match,
direct address and unmixed audio establish ownership. A mismatch, mixed sample
or uncertain result discards the attempt. Start again with the wake phrase.
Mute, session close and inactivity erase the pending wake. After acceptance
the client uses the enrollment sample to check each subsequent turn.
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

### Moving the Pi.dev voice pilot to a Raspberry Pi

Copy the source checkout including the hidden `.agents/skills` directory and any new source files in the worktree. The Pi launcher explicitly loads the project’s `conversational-ux` skill. In Pi, invoke `/skill:conversational-ux` for dialogue-design work. Its MIT license travels with the skill. [Pinned upstream source](https://github.com/Owl-Listener/designer-skills/tree/9a6930cf84a822eb458624bd11c61aac5bbdf224/interaction-design/skills/conversational-ux)

Keep native dependencies device-specific. Install a Linux ARM64 Python environment with the audio stack and PortAudio on the board, install Node there, and let setup install platform-appropriate Pi and Piper packages and bake the voice clips. Mac virtual environments and `node_modules` contain host binaries. Provision `OPENROUTER_API_KEY`, `DEEPGRAM_API_KEY` and `BRAVE_SEARCH_API_KEY` privately on the board. The private profile, earlier chats and credentials require a separate intentional transfer. Run the following from the checkout after installing the ARM64 prerequisites.

```sh
ME3_CLIENT_HOME="$PWD" VOICECHAT_PYTHON="$PWD/.venv-pi/bin/python" \
  bash integrations/voicechat/start.sh --live-benchmark --terminal
```

Enter `/me3 duplex` and ask for one news story or a local page. Validate microphone, speaker and interruption timing on the target board. The recorded pilot results are from the Mac.

### BMO project trust and startup checks

Run `bash integrations/voicechat/start.sh --live-benchmark --sanity` from the transferred checkout. It prints the canonical trusted folder, private Pi profile, local CLI version, subagent roles, workflow count, voice setup, and input/output device counts. It runs Smart Turn on synthetic silence. API key presence is checked without printing values.

The launcher installs Pi 0.84.2 under `integrations/voicechat/node_modules`. It sets the profile to `.local/pi` in the ME3 installation and runs the worker with its separate `.local/voice-worker/agent` profile. Linked ME3 worktrees reuse the original ME3 project's login. An extracted standalone copy creates its own profile. The launcher records trust for the exact checkout in that profile on first boot. A saved rejection stops startup. To change it deliberately, run `bash integrations/voicechat/start.sh --trust-project`. On interactive setup failures BMO plays a bundled instruction using the native audio player when available. The terminal prints the specific repair even before a renderer or model is installed.

Delegated software troubleshooting and code review default to Superpowers’ `systematic-debugging`. Say “Figure out why my Pages publish failed,” followed by the exact error and any relevant logs. An explicitly requested workflow overrides the default. In Pi, `/skill:systematic-debugging` also loads the workflow directly. The foreground can choose a planner, reviewer or writer via `subagent`. Each assignment has a separate local Pi session, uses the existing durable queue, and returns a checkable job result. One heavy job runs at a time. These roles work from the supplied brief and have no shell or filesystem tools. The 15 vendored Superpowers v7.0.2 workflows and their supporting files travel in the source archive. [Pinned upstream release](https://github.com/obra/superpowers/tree/22f0b463e7a5e579904dd6211a520321035526f7)

The project Pi also exposes `/skill:bmo-frontend-design`. A normal website request automatically gives the website worker the [design skill](../integrations/voicechat/skills/bmo-frontend-design/SKILL.md) and the current readable theme tokens. “Build a reading list” uses those defaults. “Make the reading list black and white with serif headings” specifies its own look. The approved-facts portfolio uses its existing fixed template. When transferring the skill library, include the Superpowers `skills/` directory with its adjacent `LICENSE` and `UPSTREAM.md`. The BMO design skill is original project guidance.


### Researching a personal portfolio in the project Pi launcher

For a local site about yourself, fill in your name in `USER.md` and ask Pi to
make the site. Pi can start with that name alone, choose the layout and return
a verified GitHub Pages ZIP in **Agents**. This path uses the configured Pi
model and works without a Brave key.

With the project worker model and `BRAVE_SEARCH_API_KEY` configured, say “Make me a portfolio website and look up my work.” The launcher installs its pinned copy of pi-web-search in `integrations/voicechat/node_modules`. Only the research worker gets its Brave search tool. Its query uses the approved name. The worker reads search results in a temporary Pi session and sends them to the configured worker model.

Set **Public search name** in the project's private `USER.md` to allow immediate lookup for this request. With only **Full name, if useful** filled in, BMO asks once for permission to send that name to Brave and process the public results with the configured worker model. BMO reads up to three candidate facts and shows their source links in the Pi tool result. Say “use the first and third,” identify a fact by its distinctive words, or say “approve all.” A plain “yes” at the fact review repeats the choices. “Review my portfolio” returns to the choices in the active session. “Discard my portfolio” clears them.

The host builds the selected copy into a static portfolio and puts its verified ZIP in **Agents**. The BMO window previews the page and offers its standalone HTML. Ask Pi to push the verified site to GitHub Pages for your repository. [Voice commands and publication setup](BMO_SETUP.md#publish-a-bmo-website-to-github-pages)
