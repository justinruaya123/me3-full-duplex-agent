# ME3: Pi-default full-duplex agent

The [two-host deployment guide](docs/DEPLOYMENT_2026-11-18.md) covers client Kokoro and server Whisper. Choose conversation and delegated inference independently in the [client role settings](docs/SETUP.md#choose-the-two-llm-roles). Run `./benchmark.sh` for the current BMO agent in the linked voice worktree (Deepgram Nova-3, DeepSeek on Pi.dev, and BMO Piper ONNX). The earlier Whisper/Kokoro benchmark is available via `./benchmark.sh --legacy`. See the [benchmark guide](docs/BENCHMARK.md) for the smoke run and report locations.

Continues `prototype/hermes-duplex-v1` at `642cc73` through
`feat/pi-full-duplex-v1` and `hermes/benchmark-latency-v1`; the published branch
for setup and testing is `main`. The [November 4 specification](docs/ME3_SPEC_2026-11-04.md)
supersedes the older Hermes-first default. The controller remains harness-neutral;
Hermes and the older OnIt/ME2-related baseline remain available.

A long-lived local runtime owns durable jobs. Voice sessions own microphone,
turns and playback. Ending/muting a voice session leaves delegated work running.
Only committed, owner-verified speech can authorize jobs or previews. Pi workers
never speak and have arbitrary shell/tools disabled; the host validates static
website files, runs trusted syntax checks, and starts read-only loopback previews
only on request. Foreground inference is configured independently. Historical Qwen and Nemotron profiles remain available.

For development, start with the [architecture review and diagrams](docs/ARCHITECTURE_REVIEW.md).
Comment on diagram or decision IDs in chat; the agent maintains the design,
implementation and verification behind those comments.

## Main Pi tools

Ask a public factual question for a brief Brave answer, or ask for news or research to get web sources. Ask Pi to prototype a page to watch it render as the model writes. The GitHub tool can clone, pull, commit selected chat files, push, and configure GitHub Pages with terminal approval. Setup, examples, and microphone-off launch instructions are in the [main Pi tools guide](docs/SETUP.md#main-pi-tools).

## November 18 deployment

The client owns playback and synthesizes speech with local Kokoro ONNX by default. Whisper stays on the authenticated speech server. Select `ME3_TTS_BACKEND=server` to send synthesis to that server too. The template selects GPT-6 Luna with reasoning off through local Pi.dev for conversation. A separate local Pi.dev process handles jobs. A direct Qwen or compatible HTTP endpoint is also selectable for either role. Brave handles requested lookups. Personalized sites use explicitly public profile fields. The [two-host deployment guide](docs/DEPLOYMENT_2026-11-18.md) includes installation, model hashes, commands and unpassed gates.

## Run ME3 in Pi.dev

On the Mac, run `python3 start.py` from the checkout. It installs the client dependencies, Pi.dev, Chromium and local Kokoro, prompts for optional credentials in the terminal, then opens Pi. **Press Enter at any key prompt to keep its current value or skip it.** Run `python3 start.py --setup-only` to install and configure without launching Pi. Run `python3 scripts/setup.py` later to update only credentials in the persistent `.env`. Use `python3 start.py --demo` for the trusted-room voice demo. If this Mac also hosts Whisper, see the [setup options](docs/SETUP.md#one-command-mac-setup).

On the Mac, double-click [ME3 Voice Demo.command](scripts/ME3%20Voice%20Demo.command) to open Pi in trusted-room full-duplex mode. Wear headphones. When the terminal says **Full duplex · listening**, speak naturally. Ask Pi to draft something, keep talking while the worker runs, or interrupt a spoken answer. Enter `/me3 duplex` in Pi to pause or resume voice. **F6** does the same. The mic meter below the input responds to sound. Whisper partials appear beside it under **Hearing**. Final transcripts, spoken replies and the worker’s draft appear above. This demo treats nearby speech as the terminal owner.

For the regular owner-verified profile, run `./scripts/me3.sh`. It opens the microphone automatically and uses the configured wake phrase and enrollment flow. Typing remains available at any point.

| In Pi | What happens |
| --- | --- |
| Say “Please delegate a task to write a checklist for a stargazing night.” | The local worker drafts it while the voice conversation continues. |
| Speak again while Pi is answering. | The trusted-room demo stops its current reply and listens for the new turn. |
| Enter `/me3 duplex` or press **F6** (Fn + F6 on media-key Mac keyboards). | Pauses or resumes full-duplex mode for the whole conversation. |
| Type `/me3 jobs` or `/me3 result JOB_ID`. | Inspect recent jobs or read the full result in the terminal. |
| Type `/me3 enroll OWNER` after the configured wake phrase. | Deliberately arms enrollment for the owner-verified profile. |

Every main Pi chat has a private work folder. Type `/me3 folder` for its path, or ask “What are my files here?” Save a note with `/me3 save plan.txt = Meet at noon`. You can then ask by voice, “What time is the meeting in plan dot txt?” A new chat gets a fresh folder. Resuming a chat restores its folder.

The package manifest registers the extension in `me3/pi_extension.mjs`. The launcher loads the client environment, selects Luna with reasoning off, and allowlists the ME3 routing and session file tools. The interactive Pi model handles typed turns. Voice uses a separately interruptible Pi RPC session through the same local runtime. [Setup and session lifecycle](docs/SETUP.md#native-pidev-terminal)

## Historical Mac setup and reproduction

Python 3.13 and Node are required for the Mac setup. Pi `0.84.2` is already
installed in the validation environment. Setup uses isolated environments:

```sh
./scripts/setup-macos.sh --speech-server
# Edit .env: foreground API/model, speech token, wake and verifier configuration.
./scripts/me3.sh doctor
```

The ignored `.env` is created with placeholders without overwriting an existing
file. Fill private operator credentials locally. The tested selection is
`openai-codex/gpt-6.1-sol`; its local RPC and real inference were verified.
Each account/target must verify its own access; no model fallback is automatic.
Configure Pi in the isolated directory selected by `PI_CODING_AGENT_DIR`:

```sh
./scripts/me3.sh pi
# In Pi: /login, then select ChatGPT (OpenAI Codex).
# Or explicitly configure the provider/API key you intend to use.
./scripts/me3.sh pi --list-models sol
./scripts/me3.sh doctor --pi-rpc       # Local protocol/model check, no inference.
./scripts/me3.sh doctor --inference    # Explicit real-provider calls after setup.
```

ChatGPT subscription sign-in and API-key billing are distinct provider choices.
ME3 does not change provider accounts, billing or model selection. See the
[setup guide](docs/SETUP.md) for exact fields, the speaker-verifier contract and
precise remaining acceptance gates.

## Historical Mac launch

Set `ME3_TTS_BACKEND=server` in the historical client environment.

```sh
# Terminal 1: separate authenticated MLX Whisper/Kokoro service.
./scripts/me3.sh speech --check --output .local/voice-check.wav
./scripts/me3.sh speech
# Terminal 2: local runtime and trusted text console.
./scripts/me3.sh console
# Or attach actual Pipecat local audio, after ownership service configuration:
./scripts/me3.sh voice
```

Console commands include `/site build a portfolio`, `/jobs`, `/status ID`,
`/revise ID make it blue`, `/result ID`, `/preview ID`, `/cancel ID`, `/focus ID`,
`go back`, `/end`, and `/start OWNER`. `/end` ends the session; `/quit` explicitly
shuts down the runtime and marks unfinished work interrupted. A restart does
not replay unknown actions. Voice wake opens a candidate; `/enroll OWNER` must
be armed locally before a clean reference can establish ownership. `/mute`
clears capture/reference state independently of inference. Use `/end` and
`/voice` to open a fresh voice session after muting.

## Personalized memory (optional)

Set `ME3_MEMORY_ENABLED=1` in your private `.env` to retain owner-scoped text
conversations across sessions/restarts in the selected runtime's `memory.sqlite3`.
Voice can recall relevant exchanges from the current conversation and the same
owner's two most recently closed sessions. An explicitly saved preference or
project decision stays available across that window.
Say “remember that I prefer concise answers,” ask about earlier conversations,
or save named projects with `/project NAME = DETAILS`. Relevant saved notes can
personalize explicit worker requests while you keep talking. No extra model,
vector database or service is needed. `/memory`, `/forget KEY`, and
`/memory off`/`clear` provide inspection and privacy controls.

Memory is bounded, requires renewed ownership, never authorizes actions and is
disabled for course benchmark sessions. Retrieved context may reach your selected
inference provider. See [memory setup, examples and deletion limits](docs/MEMORY.md).

## Verify

```sh
.venv313/bin/python -m unittest discover -s tests -v
.venv313/bin/python -m me3.duplex_demo
.venv313/bin/python -m compileall -q me3 tests integrations
./scripts/me3.sh doctor --audio
```

Some tests open loopback sockets. A restricted runner must grant that capability;
a blocked bind is a failed environmental check, never a passed preview test.
Pipeline tests explicitly skip when optional Pipecat is absent. Their inference
and transport fixtures are labelled; they are not acoustic or provider tests.

The unchanged canonical ME3 benchmark is supported through
`integrations/fdbench_entry.py`, with private fresh-session control through the
official assistant/reset hooks. Course runs globally bypass ownership; separate
ownership runs keep it enabled. The final real Mac run completed 60/60 items and
72 recordings using Whisper Turbo, Qwen and Kokoro. E2E mean/p95 was
**2.552/3.711s**, over 29 timed replies; WER was **1.449%**. One of 30 phrase
trials had no recorded reply. ASR final **1.470/2.036s** and TTS p95 **0.696s**
still exceed their targets; small interruption samples and semantic failures
remain unqualified. See [canonical metrics and limits](docs/BENCHMARK.md).

The verified implementation and its evidence are published on `main`. Follow the
[planned Raspberry Pi pull/setup/testing procedure](docs/RASPBERRY_PI_TESTING.md)
for a later target run. It keeps jobs/orchestration on the Pi and only inference
offloaded. That procedure has not been executed on Raspberry Pi hardware here.

Current evidence, counts, measured software/device probes and unpassed gates
are in [DUPLEX_STATUS](docs/DUPLEX_STATUS.md). No GPT Live parity, p95 acoustic
latency, physical speakerphone/AEC, 30-minute soak or Raspberry Pi qualification is claimed.
