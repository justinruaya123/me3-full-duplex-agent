# ME3 architecture review

Use this page to review architecture and intended behavior in chat. Refer to a
diagram ID and a component or arrow, or just describe the change in plain words.
For example: **"D2: keep completion quiet until I ask"** or **"D3: what reaches
the inference provider?"** No special comment syntax is required.

## Working agreement

You set direction and comment on responsibilities, boundaries, interaction and
tradeoffs. The agent investigates the code, proposes designs, implements agreed
changes, writes behavioral regressions and runs verification. You can inspect
code whenever useful; reviewing code is not a prerequisite for giving feedback.

For each meaningful architecture or behavior change:

1. The agent states the problem, shows only the affected diagrams and gives a
   recommendation with at most three decisions that need your input.
2. You comment here in chat. Diagram IDs (`D1`, `D2`, `D3`) and decision IDs
   (`R1`, `R2`, `R3`) stay stable across revisions. New topics get new IDs.
3. The agent translates comments into an updated proposal and records the agreed
   outcome beside each decision. A comment or question alone is not agreement.
   If a request conflicts with ME3's philosophy, the agent explains the conflict
   and clarifies the intended behavior before implementing it.
4. Within the agreed scope, the agent handles implementation details without
   repeated confirmation. Behavior changes start with a failing behavioral test
   and finish with the project-required verification and updated diagrams.
   Routine work already covered by a decision does not need another design round.
5. The agent reports what changed, exact test counts/skips, remaining failures
   and the kind of evidence obtained. Implementation and qualification are
   separate: a diagram or fixture test does not prove live support.

Keep each review focused on one change. Label diagrams **Current** or
**Proposed**, include the source revision, and keep proposals separate from the
implemented map until the code changes. Record measurements and acceptance gates
in [DUPLEX_STATUS](DUPLEX_STATUS.md), with links from the relevant decision.
This page adds no product behavior or qualification claims.

We considered a shared Figma/FigJam board and a chat-only workflow. You selected
repository Markdown/Mermaid with comments in chat on November 17, 2026. This keeps
the review with the source and gives subsequent sessions the same context.

## November 18 implemented boundaries

These diagrams describe the November 18 working tree based on `main@edae1a1`. The prior maps and evidence remain available below. [Deployment and gates](DEPLOYMENT_2026-11-18.md) · [Measurements](DUPLEX_STATUS.md)

### D1 — Voice, inference and actions

```mermaid
flowchart LR
  subgraph client["Client host"]
    mic["16 kHz mic, echo handling, Silero"] --> turn["Rolling capture, SmartTurn and loopback owner verifier"]
    turn -->|"Committed owner turn"| c["Controller"]
    c <--> j["Durable jobs and artifacts on client"]
    c --> s["Single speech scheduler"]
    s -->|"Default"| local["CPU Kokoro ONNX"]
    local --> pcm["Epoch-fenced 24 kHz output"]
  end
  subgraph server["Speech inference host"]
    asr["MLX Whisper large-v3-turbo"]
    tts["Server Kokoro"]
  end
  turn -->|"Bounded WAV"| asr
  asr -->|"Revisable transcript"| turn
  s -->|"Explicit server selection"| tts
  tts --> pcm
  c <--> fg["Configured foreground: Qwen, compatible HTTP, OpenRouter or local Pi.dev"]
  j <--> worker["Configured worker: local Pi.dev or direct HTTP inference"]
  j -. "Job events and visible Pi drafts" .-> inspector["Loopback browser client"]
  inspector -->|"Continuous 16 kHz frames"| bv["Client Silero and rolling capture"]
  bv -->|"Speech windows"| asr
  bv -->|"Voice onset pauses browser playback"| inspector
  asr -->|"Final text + local SmartTurn check on the same PCM"| browserTurn["Loopback demo owner"]
  browserTurn --> c
  c -->|"Resume on acknowledgment, invalidate on correction"| inspector
  pcm -->|"Web Audio playback and receipt"| inspector
  c -. "Turn and speech events" .-> inspector
  inspector -. "Owner-scoped memory read" .-> memory["Demo owner memory"]
  c <-->|"Authorized query and citations"| brave["Brave"]
```

### D1 · Native Pi terminal (November 20 working tree on `edae1a1`)

```mermaid
flowchart LR
  setup["Mac setup · python3 start.py"] --> pi["Interactive Pi.dev · Luna"]
  pi -->|"Full-duplex mode at launch · /me3 duplex or F6 to toggle"| host
  input["Optional typed request"] --> pi
  pi <-->|"Allowed native tool and /me3 commands"| host["Local stdio host"]
  pi -->|"Explicit repository action and terminal approval"| github["Local Git and GitHub CLI"]
  pi -->|"Stream partial HTML and CSS"| proto["OpenIntelligentUI renderer and loopback preview"]
  proto -->|"Save completed prototype"| folder
  host -->|"Public fact"| answers["Brave Answers and cited short text"]
  host -->|"News or research"| search["Brave Web Search and sources"]
  audio -->|"Committed tool request, current owner and epoch"| pi
  pi -->|"Pi chat ID"| folder["Private session work folder"]
  host <-->|"List, read or create a named file"| folder
  host --> jobs["Owner-scoped SQLite supervisor"] --> worker["Separate Pi.dev worker · Sol"]
  worker -->|"Visible draft"| widget["Worker widget in Pi terminal"]
  host -->|"Attach local mic and speaker"| audio["Local Pipecat duplex controller"]
  audio <--> mcp["ASR, TTS and task MCP · private Unix socket"]
  mcp <--> whisper["Authenticated Whisper"]
  mcp --> kokoro["Local Kokoro and speaker"]
  mcp <--> jobs
  audio -->|"Committed owner turn after VAD, Whisper and SmartTurn"| fg["Interruptible conversation LLM"]
  fg -->|"Streamed reply clauses for Kokoro"| audio
  fg -->|"Request needs a deliverable or longer analysis"| proposal["Controller validates the proposal"] --> jobs
  audio -->|"Mic peak levels, accepted Whisper revisions, reply clauses and playback receipts"| host
  host -->|"Session-scoped display events"| voice["Live voice widget in Pi"]
```

R6 makes the interactive Pi.dev session the operator interface. The Python runtime owns audio, durable work, memory and action authorization. The terminal allowlists routing, session files, GitHub and streaming prototypes. Replacing a Pi chat rebinds the folder and restores the selected mic mode. The supervisor keeps running. Explicit terminal shutdown interrupts outstanding jobs. The historical browser inspector has been withdrawn from launchers and package assets.

### D1 historical browser course profile — November 19

```mermaid
flowchart LR
  subgraph pi["Client host · Pi 4/5 target, Mac demo"]
    mic["Browser microphone"] --> vad["Silero · 16 kHz continuous capture"]
    vad -->|"Analyze captured speech at a pause"| turn["Pipecat Smart Turn v3 · local ONNX"]
    turn -->|"End-of-turn evidence"| harness["ME3 controller and MCP clients"]
    harness <--> asrmcp["me3-asr · transcribe"]
    harness --> ttsmcp["me3-tts · speak / tts_cancel"]
    ttsmcp --> kok["Local Kokoro"] --> speaker["Browser speaker"]
    harness <--> taskmcp["me3-tasks · submit, inspect, retrieve, revise, cancel, preview"]
    taskmcp <--> jobs["Durable local supervisor and worker"]
    vad -->|"Course barge-in stops old playback"| speaker
  end
  asrmcp <-->|"Authenticated inference"| whisper["Whisper inference server"]
  harness <-->|"Foreground stream · cancel on barge-in"| fg["Foreground LLM · GPT-6 Luna, reasoning off in Mac demo"]
  jobs <-->|"Independent work"| worker["Selected worker inference"]
```

In the Mac profile Luna streams a brief spoken reply or proposes a task or public lookup. The controller validates proposals from committed turns before dispatching to the local worker or Brave. Pipecat still supplies end-of-turn evidence.

All three local tool endpoints use MCP Streamable HTTP on a private Unix socket. ASR clip references and TTS stream IDs keep PCM on the local audio path. Onset has permission to stop output and foreground inference. New requests and job changes still require a committed turn.

### D2 — Job state and delivery

```mermaid
flowchart LR
  request["Owner request"] --> persist["Durable ID, revision and checkpoint"]
  persist --> run["One active worker, four waiting"]
  run -->|"Pi.dev text stream · job and revision"| console["Read-only browser worker console"]
  run --> checks["Settled output and host checks"]
  checks --> terminal["Durable completion or failure"]
  terminal --> tui["Pi terminal job title, status and result or status command"]
  terminal --> notice["Coalesced quiet-time offer"]
  action["Explicit Pi tool request"] --> approval["GitHub approval or prototype preview"]
  approval --> output["Terminal tool receipt"]
  output -->|"Spoken request still current"| voice
  notice --> surface{"Voice attached?"}
  surface -->|"Yes"| voice["Authorized voice delivery"]
  surface -->|"No"| console["Open trusted console delivery"]
  voice --> receipt["Delivery receipt state"]
  console --> receipt
  terminal --> suppress["Cancel or defer this revision’s announcement"]
  ask["Speak result or continue"] --> report["Current revision and outstanding report"]
  report --> kokoro["Kokoro and client playback"] --> receipt
  back["Go back"] --> status["Owner checkpoint and live job status"]
```

### D3 — Personalization and website publication

```mermaid
flowchart LR
  owner["Explicit owner instructions"] --> profile["Versioned owner USER.md"]
  owner --> db["SQLite notes, scoped decisions and aliases"]
  db --> context["Bounded owner and task context"]
  history["Current session + two most recently closed sessions for this owner"] -->|"Relevant committed user text and confirmed assistant clauses"| context
  context --> foreground["Foreground"]
  profile -->|"Public-approved fields"| website["Personal site brief"]
  website --> draft["Selected worker returns a bounded static bundle"]
  draft --> validator["Host syntax checks and offline desktop/mobile Chromium"]
  validator --> verified["Revision-bound verified bundle"]
  verified -->|"Owner requests preview"| preview["Loopback preview"]
```

### Agreed decisions

| ID | Diagram | November 18 decision |
| --- | --- | --- |
| R1 | D2 | Coalesce offers after 800 ms of eligible quiet with a 30-second cooldown. A completion keeps the current focus. Resume outstanding reports on request. |
| R2 | D1 | Pin the foreground and worker routes independently. Check the actual route before qualifying either role. |
| R3 | D3 | Keep durable memory opt-in. Publish only explicitly approved profile fields and resolve competing project references with the owner. |
| R4 | D1 | Keep Whisper on the authenticated speech server and SmartTurn on the client. Default to pinned client-side Kokoro. Server synthesis requires explicit selection. Keep the speaker verifier on client loopback. |
| R5 | D1 | Select the foreground and worker independently in the client environment. The supervisor owns jobs and validates worker output for both direct HTTP inference and local Pi.dev. The speech host needs only its own speech configuration. |
| R7 | D1, D3 | Stream conversational replies as speakable clauses. Ask for missing intent or source material. Delegate requested deliverables and longer analysis to the local supervisor. With memory enabled, conversation recall covers the current session and the owner's two most recently closed sessions that recorded conversation. Explicit notes and project decisions have their own lifetime. |
| R8 | D1, D2 | Bind the work folder to the actual Pi chat ID and owner. Confirm live mic frames after output transport startup and show capture stalls. Display job state immediately and keep spoken notices behind the quiet-time gate. |
| R9 | D1, D2 | Route public facts to Brave Answers and news or research to Web Search. Run explicit GitHub operations behind per-action terminal confirmation. Stream prototype arguments to a local OpenIntelligentUI preview and save the result in the chat folder. A new voice turn invalidates earlier voice authority. |

<details>
<summary>November 17 architecture at edae1a1</summary>

### November 17 source and authority

These maps describe **main at `edae1a1`**, pulled on November 17, 2026. They are
source-based architecture descriptions, not results from a live deployment.

- [November 4 specification](ME3_SPEC_2026-11-04.md) defines the architecture and
  philosophy; [SETUP](SETUP.md) documents implemented profiles and prerequisites.
- [MEMORY](MEMORY.md) describes opt-in runtime text memory and deletion limits.
- [DUPLEX_STATUS](DUPLEX_STATUS.md) records dated evidence and unpassed gates.
  Settings recorded on another host are not proof of this checkout's settings.
- [DUPLEX_ARCHITECTURE](DUPLEX_ARCHITECTURE.md) retains the historical November 2
  design. Its Hermes-first recommendation is superseded.
- `hermes/conversation-return-v1` at `d19bbd7` remains a separate candidate. Its
  persistent return preferences, hesitation guards and listening cues are not
  part of this main snapshot. Its retained benchmark reruns did not pass the
  non-regression gate; keep that distinction when reviewing proposed behavior.

### November 17 D1 — responsibilities and inference boundary

```mermaid
flowchart TB
    subgraph HOST["Local runtime host: Mac; Pi target qualification pending"]
        IO["Microphone and playback transport"]
        INPUT["Ownership, ASR revisions and turn readiness"]
        CONTROL["Harness-neutral controller"]
        FG["Foreground adapter: Qwen / Nemotron or explicit pi-fast"]
        JOBS["Owner-filtered jobs and durable supervisor"]
        WORKER["Local worker harness: Pi default / Hermes compatible"]
        VERIFY["Host artifact validation and explicit local preview"]
        OUTPUT["Single speech authority and playback fencing"]
    end
    subgraph INFERENCE["Configured inference services; may be offloaded"]
        ASR["Whisper large-v3-turbo"]
        CHAT["Selected foreground model"]
        TASK["Selected worker model"]
        TTS["Kokoro"]
    end
    IO --> INPUT
    INPUT -->|"PCM for recognition"| ASR
    ASR -->|"Revisable text"| INPUT
    INPUT -->|"Committed, verified owner turn"| CONTROL
    CONTROL --> FG
    FG --> CHAT
    CHAT --> FG
    FG -->|"Response text"| CONTROL
    CONTROL -->|"Explicit job command"| JOBS
    JOBS --> WORKER
    WORKER --> TASK
    TASK --> WORKER
    WORKER -->|"Generated files as data"| VERIFY
    VERIFY -->|"Verification result"| JOBS
    JOBS -->|"Status and result data"| CONTROL
    CONTROL --> OUTPUT
    OUTPUT -->|"Synthesis request"| TTS
    TTS -->|"PCM"| OUTPUT
    OUTPUT -->|"Epoch-fenced PCM"| IO
    IO -.->|"Software playback receipts"| OUTPUT
```

The diagram shows logical responsibilities, not a serial scheduling guarantee.
Capture stays active during playback. The host owns orchestration, job state,
artifact checks and actions; the inference services return data. Foreground and
worker are two distinct LLM roles, with separate cancellation and configuration.
`pi-fast` is an explicit foreground alternative, not a third orchestration model.
Workers do not have a path to speech or unrestricted host tools.
Optional MCP exposes controls/tools, not audio frames. Normal voice still needs
an independent speaker/overlap/addressee verifier; its HTTP adapter is not that
engine. Physical speakerphone/AEC and Pi target acceptance gates remain open.

Source: [runtime](../me3/runtime.py), [audio wiring](../me3/audio_pipeline.py),
[controller](../me3/duplex.py), [foreground selection](../me3/foreground.py),
[Pi foreground](../me3/pi_foreground.py), [jobs](../me3/jobs.py),
[website verification](../me3/website.py).

### November 17 D2 — job completion, delivery and focus

```mermaid
flowchart TB
    REQUEST["Committed owner job request"] --> JOB["Persist job ID and revision"]
    JOB --> RUN["Local worker runs independently"]
    RUN --> CHECK["Host verifies result or records failure"]
    CHECK --> SAVED["Persist terminal job state"]
    SAVED --> OFFER["Main: candidate for an idle-boundary update"]
    OFFER --> GATES["Owner, current revision, clear turn and idle output checks"]
    GATES --> SPEAK["Single speech authority"]
    SPEAK --> RECEIPT["Confirmed software receipt acknowledges update"]
    SAVED --> ASK["Explicit status / result / preview request"]
    ASK --> CHECKS["Owner and current revision checks"]
    CHECKS --> RETURN["Return data or requested verified local preview"]
```

Completion, an update being spoken, a full result being retrieved and a focus
change are distinct events. Failed or interrupted jobs get truthful status;
completion does not authorize an action or switch the conversation's focus.
Main can offer an update when its idle/turn gates permit it. Main's `/defer ID`
holds that notice in the current session. Persistent `ask_first` and explicit
`after_topic` preferences belong to the separate candidate, not current main.

| Event | Lifetime and effect |
| --- | --- |
| Provisional speech onset | Can pause playback while retained audio permits a false-alarm resume. |
| Confirmed interruption | Fences obsolete speech/foreground output; does not cancel a job. |
| Explicit job cancellation | Targets the identified job/revision; saved files can remain. |
| Voice mute or session end | Clears/closes voice state; delegated jobs keep running. |
| Runtime shutdown | Cleans up owned resources and marks unfinished jobs interrupted. |
| Later owner reconnect | Creates fresh session authority; durable jobs and enabled memory remain. |

Source: [controller delivery and polling](../me3/duplex.py),
[runtime lifetimes](../me3/runtime.py), [owned jobs](../me3/jobs.py),
[durable supervisor](../me3/core.py), [playback ledger](../me3/incremental.py).

### November 17 D3 — optional memory boundary

```mermaid
flowchart TB
    USER["Accepted committed owner turns"] --> MEMORY["Owner-scoped bounded SQLite text memory"]
    RECEIPT["Assistant clauses with confirmed software playback receipts"] --> MEMORY
    NOTES["Explicit remember / project / forget commands"] --> MEMORY
    MEMORY -->|"Bounded retrieved text as historical data"| FOREGROUND["Foreground prompt plus live owner-filtered job status"]
    MEMORY -->|"Relevant saved notes through the host"| WORKER["Explicit worker request"]
    FOREGROUND --> FMODEL["Configured foreground inference provider"]
    WORKER --> WMODEL["Configured worker inference provider"]
    LIVE["Durable job store: current task truth"] --> FOREGROUND
```

Memory is optional and adds no LLM role, vector database or background fact
writer. The host filters by owner and bounds retention/retrieval. Stored text
does not authorize actions, switch focus or establish current job truth. Workers
receive relevant notes, not the archive or direct database access. Retrieved text
can reach the selected inference provider. Course sessions opt out. Forgetting
memory does not erase separate job artifacts, harness sessions or provider data.
See [MEMORY](MEMORY.md) for the exact bounds and deletion behavior.

Source: [memory store and session facade](../me3/memory.py),
[runtime ownership](../me3/runtime.py), [foreground context](../me3/duplex.py),
[worker context](../me3/website.py).


</details>
