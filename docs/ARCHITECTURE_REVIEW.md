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

<a id="freefall-live"></a>

## D7 · Hermes connector and ME3 as a Freefall Live provider

**Current at ME3 `e20eac7` and Freefall `97f98bf`.** D5 and D6 describe the existing controller and evidence path. Freefall's [Live agent](https://github.com/walidboulanouar/freefall/blob/97f98bf46f8c0a16b076d06df7ee9cda64954deb/src/freefall/live/agent.py) can hand a task to its planner. Its spoken stop can also stop work. The [backend registry](https://github.com/walidboulanouar/freefall/blob/97f98bf46f8c0a16b076d06df7ee9cda64954deb/src/freefall/live/__init__.py) and [Swift selector](https://github.com/walidboulanouar/freefall/blob/97f98bf46f8c0a16b076d06df7ee9cda64954deb/app/Sources/FreefallCore/Protocol.swift) do not offer ME3.

**Proposed.** [Roadmap and acceptance checks](FREEFALL_ROADMAP.md). This diagram applies only to the new provider.

```mermaid
flowchart LR
    Plugin["Hermes plugin"] -->|Attach or explicitly host| Engine["Local Freefall engine"]
    App["Freefall Mac app"] <-->|Live session, capture and playback| Engine
    Engine <-->|LiveBackend| Provider["ME3 provider in fork"]
    Provider <-->|Authenticated local media and events| Core["One ME3 duplex controller"]
    Plugin -->|Session controls| Core
    Core <-->|Verified sources| Evidence["ME4 retrieval"]
    Core <-->|Job ID, revision and result| Jobs["Local supervisor and Hermes worker"]
    Core -->|Authorized device request| Gate["Freefall safety and approval"]
    Gate -->|Scoped action| App
```

**R15 · Requested direction.** Freefall is the device backend. Offer ME3 duplex through a Hermes plugin and a Freefall Live provider. Keep model choices independent and require no Gemini Live or OpenAI Realtime account. Prefer a small connector that can follow upstream updates.

**R16 · Proposed connection.** Attach by default through supported local controls. In host mode supervise only the engine the plugin starts. The [Freefall server](https://github.com/walidboulanouar/freefall/blob/97f98bf46f8c0a16b076d06df7ee9cda64954deb/src/freefall/server/__init__.py) restricts an app-owned session to the owning app. Keep that connection intact. Use the [provider interface](https://github.com/walidboulanouar/freefall/blob/97f98bf46f8c0a16b076d06df7ee9cda64954deb/src/freefall/live/base.py) for media. MCP may carry controls only. A stock engine without ME3 support must report that limit. No automatic replacement or fallback.

**R17 · Proposed delegation.** Treat Live transcripts and tool calls as hints. After owner and turn verification, route simple device operations through Freefall and complex tasks to one local Hermes job. Keep speech stop, turn replacement, job cancellation and emergency device stop distinct. Preserve emergency input release. Require a current playback receipt to mark speech delivered. Unknown delivery leaves focus unchanged. Keep actions disabled until denial, approval and stale-request tests pass.

<a id="voice-first-grounding"></a>

## D6 · Voice-first document grounding

**R14 · Current implementation, December 3, 2026, `3208a68`.** The Rust
session owns document intent, delivered focus and evidence grants. Python
owns the local index, retrieval and checks against the original source. The
host uses verified excerpts directly by default. An operator can authorize
the configured foreground to receive the selected evidence for a grounded
response. The existing presentation protocol carries speech. A separate,
versioned wrapper binds its records to the current turn, packet and spans.

```mermaid
flowchart TD
    Turn["Committed owner input"] --> Rust["Rust session: revision, scope, epoch and delivered focus"]
    Rust -->|Raw transcript and separately resolved intent| Host["Local Python host"]
    Files["Managed files"] --> Intake["One supervised intake worker: extraction, OCR and MiniLM"]
    Intake -->|Validate and atomically publish| DB["Private SQLite generation"]
    Host -->|Turn key and cumulative phase deadline| Query["One warm retrieval process, one pending slot"]
    DB --> Query
    Query -->|Reopen matched spans, roles and original page| Packet["Host evidence packet"]
    Packet --> Local["Local excerpt composer"]
    Packet -->|Explicit model-evidence setting| Foreground["Configured foreground proposes grounded records"]
    Foreground -->|At most one anchored reread| Query
    Local --> Verify["Host validates record support and rechecks current source"]
    Foreground --> Verify
    Verify -->|Packet metadata and grounded records| Rust
    Rust -->|Admitted current segment| Media["Cascaded PCM adapter or local text display"]
    Media -->|Completed PCM receipt or explicit source selection| Rust
    Media --> View["Beemo Files and console"]
    Rust -.->|Replacement revokes foreground work| Query
```

A named file, year or course narrows the search before ranking. Each planned
scope contributes lexical and dense child candidates. The host packs up to
four verified parents and two page images, with a 2,400-token estimate and a
9,600-byte text ceiling. A required role, header or verified figure that cannot
be supplied can end the turn with an evidence-specific clarification. A model
may propose one anchored read while its remaining local budget permits.
Immediately before releasing a record, the host checks source digests,
generation, scope and exact support handles. Numeric and qualified claims have
additional conservative checks. The Rust actor enforces the matching session,
revision, packet and media epoch. [Host admission](../integrations/me4/backend.py) ·
[Evidence packing](../integrations/me4/rag_retrieval.py) ·
[Rust authority](../crates/bmod/src/rag/mod.rs)

Cascaded audio completion requires matching submitted frame counts and a
nonempty signal. A started segment or interrupted output cannot advance
spoken focus. The console provides `/select S1` for explicit selection of a
current source. Ordinary native Live suppresses untagged output after a
document request is recognized. Strict native document mode suppresses it from
startup. Native transcripts supply no completed document playback receipt.
[Receipt mapping](../integrations/me4/receipts.mjs) ·
[Live output gate](../integrations/me4/live.py)

The host fences a revoked retrieval immediately. It gives the old operation
50 ms to stop cooperatively and reaps a stalled process before replacing it.
Intake yields at source, page and embedding boundaries while foreground work
or active voice holds priority. A configured microphone can remain idle while
intake proceeds. Durable delegated jobs retain their independent cancellation
and delivery lifecycle. [Execution](../integrations/me4/rag_execution.py)

**Measured on the development Mac.** All 100 blocked-process replacement
probes completed. The 95th percentile was 3.375 µs from host revocation to
cancellation acknowledgement and 135.570 ms through the replacement worker’s
reply. In the 8-second concurrent smoke, 69 of 70 queries returned supported
spans, 32 changed generations published, and 29 digital audio frames were
consumed while both operations were outstanding. One query timed out after
forced worker replacement. Pi 5 sustained latency, thermals and physical
audible onset remain open. [Cancellation observations](evidence/2026-12-03-voice-rag-pi5/cancellation.json) ·
[Concurrent smoke](../benchmarks/voice_rag/evidence/macos-concurrent-smoke.json) ·
[Qualification procedure](../benchmarks/voice_rag/QUALIFICATION.md)

## D5 · ME4 replacement (December 1, working tree on `2c32c17`)

**R13 · Implemented trial.** The operator selected a fresh replacement with
the familiar Beemo frontend, existing environment files and attachable Hermes
or Pi.dev. The desktop window launches a local console adapter and one Rust
session actor. Delegated workers have no media interface. D6 records the subsequent
changes to document intent, retrieval and playback evidence.

```mermaid
flowchart LR
    Window[Beemo face / Files / Agents / console] <--> Bridge[Local console adapter]
    Bridge <--> Actor[bmod revisions and presentation validation]
    Bridge <--> Media{One active media adapter}
    Media <--> Cascaded[Deepgram Nova ASR / Silero and SmartTurn / warm Beemo Piper]
    Cascaded -->|matching final after confirmed endpoint| Address[Check addressee on final words and PCM]
    Address -->|accepted turn| Bridge
    Media <--> Live[GPT-Live audio / delegation hints]
    Actor -->|committed turn via bridge| Host[Local Python host]
    Host <-->|material requests| Data[Selected FTS5 pages / scoped public lookup]
    Host <--> Talker[Configured foreground / warm Pi process]
    Host --> Jobs[Durable job supervisor]
    Host -->|committed interactive lecture build| Sites[Independent local website job owner]
    Bridge -->|list or read after reconnect| Sites
    Sites --> Slides[Selected PDF pages and digest-checked images]
    Slides --> Lesson[Pi scene plan and page-specific inspection choices]
    Lesson --> Verify[Offline desktop and mobile Chromium]
    Verify -->|current revision only| Artifact[Local HTML and ZIP]
    Jobs --> Harness{Selected local worker}
    Harness --> Pi[Pi.dev RPC]
    Harness --> Hermes[Pinned Hermes runner]
    Host -->|first complete spoken string or completed presentation| Actor
    Actor -->|validated segment with revision and epoch| Bridge
```

**R13a / Cascaded playback and page retrieval.** Starting the cascaded session
prepares Pi's foreground RPC process and opens the installed Beemo Piper voice.
Deepgram final text must still pass the local commit gate. For a spoken answer,
Pi writes the answer kind and speech array first. The host submits the first
complete standalone speech record to Rust. Rust checks its shape, plain text,
source grants, revision and epoch before the bridge requests playback. A visual
dependency waits for terminal validation and its accessible fallback. The
terminal presentation must repeat the released record exactly. The bridge
plays the remaining text after the first positive playback receipt and adds
the completed answer to history after delivery. Confirmed turn replacement
revokes the old revision and media epoch.

The lecture router removes conversational framing before matching topic terms.
For a routed turn the retriever merges per-branch BM25 ranks, keeping the first
passage per archive member and physical page. Plain text and Markdown each
count as one page per member. Up to ten matching pages are ranked. The first
four supply the existing evidence budget.

**R13b / Addressee checks and accessible speech.** In cascaded ME4, the local
media adapter checks the final transcript and recent PCM before it commits a
turn or cuts existing playback. A clear vocative directed at someone else can
discard a turn. At low input levels, a self-directed announcement or a stable
phase-coherent background tone across softer speech intervals supplies additional
discard evidence. Quiet speech with a strong repeated reflection across multiple
windows can also be discarded if its words sound like a direct command. Calling
Beemo explicitly bypasses these checks. An invited answer,
overlapping reply or recent exchange bypasses the acoustic check. A discarded
turn releases the temporary playback hold. This is a local heuristic for an
open microphone. It does not verify speaker identity.

The foreground defaults to speech that makes sense without seeing the screen.
If Pi sets a visual dependency and omits its spoken alternative, the host asks
the same foreground once for the missing spoken strings. The original visual,
speech ordering, evidence IDs and any segment already released stay bound to
the same turn. Rust validates the completed presentation before final delivery.

**R13c / Side talk and a missed endpoint.** The final-transcript check recognizes
an opening personal name or household form of address followed by a separate
clause. It also recognizes common ASR punctuation differences. Calling Beemo,
asking about the name, or listing names as topics keeps the turn eligible.
The local dictionary is the Names Corpus v1.3 compiled by Mark Kantrowitz with
additions by Bill Ross. The bundled archive includes its original notice.
[NLTK corpus archive](https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/names.zip)

If SmartTurn reports an incomplete turn, a native Deepgram endpoint covering
the end of voiced input can corroborate a settled, punctuated sentence after
640 ms of VAD quiet. The final words must still match before dispatch. With
only a settled segment, the controller keeps its one-second corroboration
window. During an uncertain pause the listener cue requires settled words
covering the last speech and evidence of continuation, such as a trailing
conjunction or hesitation. A truncated interim question can then finish quietly.
The Deepgram adapter can send up to two seconds of buffered onset audio when
Silero opens late. A 240 ms quiet interval bounds this lookback. During or
soon after Beemo playback, only the original 240 ms of pre-roll is eligible.

For a personal spoken statement with no question or material request, the
host asks the current foreground for one short spoken reply and wraps it in
the ordinary Rust-validated presentation. This avoids opening a lecture
collection because a social remark shares common words with a passage.
Requests for documents, assistance or clarification use the full presentation
path. Explicit file requests keep their grounding requirements.

D1's single-speaker boundary and D2's separation of job completion and
delivery apply across frontends. The account smoke, recorded-input trial and
remaining acceptance gates are in [the baseline](BASELINE.md).

**R13d / Spoken replies and ambiguous household address.** For an ungrounded
voice question that needs no display, Pi can return a short first sentence and
optional detail. The host releases the first complete JSON string as a speech
segment. Rust validates the segment and checks its identity again on terminal
delivery. The Beemo worker trims leading synthesis padding once per submission
and keeps 40 ms before the first audible sample. If the operator opens the
cascaded microphone while Pi is warming, the console opens it when the host
confirms readiness. A second toggle cancels the pending request. The same
readiness check applies when switching back from native audio.

Deepgram can report an endpoint after 300 ms on the cascaded path. A settled
question with matching provider and SmartTurn endpoints can use the shorter
pause. Question punctuation or a direct question opening supplies the wording
signal. The local controller checks the final transcript before dispatch. For an
uninvited remark, a low-confidence opening “roomy,” a statement about a recurring
condition and a short household activity proposal can together indicate “Roomie”
as the addressee. Explicitly addressing Beemo or answering an invitation keeps
that ambiguous turn eligible.

**R13e / Website job lifetime.** ME4 returns a job ID when the local owner
accepts an interactive lecture build. Native Pi uses its current chat's
website tool and the original committed request. One process owns the job
store while work is active. Closing the console, Pi chat or stdio bridge
detaches the client. A fresh ME4 console can list or read the result, and a
resumed Pi chat can query its own jobs. Explicit cancellation is revision
checked. An actual owner process crash retains the interrupted-job record.
The job carries the selected source and index. The generator supplies Pi
with the original pages, embeds the cited images, and builds the local
viewer. Publication requires successful offline desktop and mobile checks.

**R13f / Automatic Live delegation.** The D1/D2 GPT-Live prototype matches a
Live delegation hint against locally committed speech. D5 reuses that matching
boundary with the ME3 speaker verifier.

Live decides when to consult the backend. The local host sends each matching
owner-verified, committed turn once. Beemo Settings handles initial speaker
enrollment, and the frontend shows backend progress. An unmatched hint,
partial transcript, or obsolete revision cannot initiate backend work. The
host continues to authorize each action.
Retrieval from the selected collection, local drafting, and scoped build and
test actions can use preauthorized capabilities. Publishing, destructive
changes, and external commitments require separate approval under the
November 4 specification. Operator setup provisions privileged dependencies;
the Pi process has no runtime sudo capability.

```mermaid
flowchart LR
    Live[GPT-Live delegation hint] --> Match[Match hint to current committed turn]
    Turn[Owner-verified local turn] --> Match
    Match --> Host[Local backend and action authorization]
    Host --> Pi[Pi foreground or delegated worker]
    Host --> Window[Beemo frontend status and result]
```

**R13g / Independent Pi terminal and browser mirror (proposed).** The current
Console pane starts a Beemo bridge PTY when its browser connects. The proposed
Pi terminal lives under local host ownership and survives browser disconnects.
The graphical Beemo window can subscribe to or hide a bounded terminal screen
stream. Reopening the stream shows the current screen. Hiding the stream,
muting the microphone, and closing the browser leave the Pi session and its
jobs running. Beemo voice and typed requests continue through the existing
host control path.

**Focus Pi** foregrounds the local terminal associated with the stream. If
the terminal accepts direct input to the same Pi session, the host arbitrates
between that input and new Beemo dispatches. A read-only mirror needs no input
handoff. The terminal does not confer additional tool or speaker authority.

```mermaid
flowchart LR
    Beemo[Beemo voice and typed requests] --> Host[Local orchestration host]
    Host -->|Authorized work| Pi[Independent local Pi session]
    Pi --> Terminal[Local terminal screen]
    Terminal -->|Read-only screen stream| Mirror[Optional Beemo Pi pane]
    Mirror -.->|Focus Pi| Terminal
```

**R13h / Launch Beemo from Pi.** The local operator invokes `/beemo` in Pi.dev.
The command starts the installed graphical launcher, which reopens an existing
window when a session is running. The command is a Pi UI entry point. The
existing Beemo session, speaker ownership, and host action policy still govern
all conversation and work.

```mermaid
flowchart LR
    Operator[Operator in Pi.dev] -->|"/beemo"| Launcher[Local graphical launcher]
    Launcher --> Window[Beemo window]
```

**R13i / Live delegation status and Agents monitoring.** A Live delegation
hint and a running Pi job are distinct events. An unconfigured speaker
verifier blocks the hint. Beemo reports the reason to Live and shows it in the
window. The host publishes a read-only view of the current owner's job
revisions, including streamed Pi output and settled result excerpts. Opening
the view does not acquire the supervisor lock or start worker work.

```mermaid
flowchart LR
    Live[Live delegation hint] --> Gate[Local speaker and turn checks]
    Gate -->|Blocked reason| Window[Beemo Console and Agents]
    Gate -->|Authorized request| Host[ME4 host]
    Host --> Pi[Local Pi worker]
    Pi -->|Current revision output| Watch[Read-only job view]
    Watch --> Window
```

**R13j / Project lecture context.** Beemo's working folder is the lecture
collection selected by the operator and displayed in Files. The host exposes
its indexed folder tree to browse requests and identifies available lecture
topics to both foreground roles. When the 2026 theory branch is present,
unqualified lecture questions and examples use that branch. APIs resolve
source content through the selected index and the existing citation checks.

```mermaid
flowchart LR
    Files[Selected lecture index] --> Browse[Local folder listing]
    Files --> Default[2026 theory topic catalog]
    Browse --> Beemo[Beemo frontend]
    Default --> Live[Live prompt context]
    Default --> Search[Scoped groundings for Pi]
```

**R13k / Beemo project file intake.** The operator adds project material under
`files/`. Beemo watches that tree, extracts passages and OCR text, embeds the
passages locally, and publishes a new private index after a stable refresh.
Managed intake has a 128 MiB aggregate input and extracted-text budget.
Per-file and archive limits are unchanged.
The Files panel and grounded answers use the same index. Text and vector
matches contribute to ranking. The 2026 theory lectures remain the default
for course examples. The intake does not scan outside the selected tree.

```mermaid
flowchart LR
    Files[Project files folder] --> Scan[Local change detection]
    Scan --> Source[Verified source bytes]
    Source --> Passages[Native text and OCR passages]
    Source --> OCR[Reuse saved terms or run bounded local OCR]
    OCR --> Passages
    Passages --> Embed[Local MiniLM embeddings]
    Passages --> Store[Atomically published SQLite index]
    Embed --> Store
    Store --> View[Files panel]
    Store --> Memory[Bounded dense vector cache for current generation]
    Store --> Rank[BM25 and streaming vector fallback]
    Memory --> Rank
    Rank --> Answer[Cited evidence for Beemo]
```

The retrieval process keeps one collection generation of vectors and parent
offsets in up to 32 MiB. It loads the matrix on demand and replaces it when
the selected collection or generation changes. Filename and directory scope
come from the same SQLite snapshot as the ranking. Larger indexes stream
their vectors from SQLite. Selected citations still reopen verified sources.

**R13l / Default Mac launch.** `python3 start.py` prepares the Mac client and
opens the shared Beemo frontend. Pi.dev's `/beemo` opens the same installed
window. The launcher reuses the configured environment and presents a
microphone-off session. The window starts the console bridge through the
platform's PTY and routes turns through the local ME4 controller.

```mermaid
flowchart LR
    Start[Mac start.py] --> Setup[Mac client setup]
    Setup --> Bmod[bmod window]
    Pi[Pi.dev /beemo] --> Bmod
    Env[Operator environment] --> Bmod
    Bmod --> Window[Loopback Beemo window]
    Window <-->|Platform PTY| Console[ME4 console bridge]
    Console <-->|Bounded control frames| Controller[Rust session controller]
```

**R13m / Warm Files readers.** The loopback window keeps separate readers
for branch listings and text previews. Each reader opens the latest
published SQLite generation for its request. A preview also reopens and
checks the source. The window owns reader timeouts and shutdown. Cited
images retain a separate, bounded render request.

```mermaid
flowchart LR
    Files[Files panel] --> Window[Loopback Beemo window]
    Window --> Branch[Warm branch reader]
    Window --> Preview[Warm preview reader]
    Branch --> Index[Current read-only index]
    Preview --> Index
    Preview --> Source[Verified source bytes]
```

**R13n / Named course and lecture contexts.** Managed Files can contain
independent course folders under `courses/` alongside the versioned
lecture tree. The project catalog exposes course names. A question that
names several contexts gets a scoped search for each one. The first
verified hit from each search gets its place in the existing four-citation
budget before additional hits are added.

```mermaid
flowchart LR
    Question[Question naming course or lecture materials] --> Plan[Resolve scopes from project catalog]
    Plan --> Course[Course slides or reference search]
    Plan --> Lecture[Versioned theory search]
    Course --> Merge[Interleave verified citations]
    Lecture --> Merge
    Merge --> Answer[Foreground evidence packet]
```

## D4 — ME4 collection retrieval (November 24, base `2c32c17`)

**R10a · implemented terminal prototype.** A trusted local operator selects one
file, directory or ZIP. The host publishes a private SQLite passage index with
an atomic replacement. Search reopens the original source and checks its digest.
An explicit `ask` passes bounded excerpts to the configured tool-free foreground.
The host reopens the cited text again after inference and returns each claim with
its quotation. The user can inspect whether that quotation supports the claim.
[Terminal commands](../README.md#read-and-ask-about-local-files) · [Measurements](DUPLEX_STATUS.md#november-24--file-reading-prototype-and-grounded-answers)

```mermaid
flowchart LR
  files["Selected local source"] --> index["Private passage index"]
  question["Question or summary request"] --> search["Search or sample passages"]
  index --> search --> read["Reopen source and verify cited text"]
  files --> read
  read --> prompt["Bounded evidence prompt"]
  prompt -->|ask| model["Configured tool-free foreground"]
  model --> check["Resolve quote and recheck revision"]
  check --> terminal["Terminal answer and citations"]
```

**R10b · Project context and public research (November 25).** The local operator indexes a project-wide drop folder. The CLI and Pi's typed `/me3 context` command use the same retrieval and citation checks. Attach images only for the selected evidence. A separate public query can restrict Brave results to a domain. The automatic public lookup classifier also rejects explicit slide, page, attachment and filename references. Speaker authority and job lifecycle continue under D1/D2.

```mermaid
flowchart LR
  files["Project context folder"] --> index["Local SQLite page text and filenames"]
  question["Typed context question"] --> select["Rank up to four passages or use an explicit page"]
  index --> select --> render["Reopen source and render selected pages"]
  render --> model["Configured tool-free foreground"]
  model --> verify["Recheck source and resolve quote or page and box"]
  verify --> reply["Cited answer in CLI or attached Pi chat"]
  verify --> crop["Operator requests crop or outlined original"]
  public["Explicit public query and optional domain"] --> brave["Brave Web Search"]
  brave --> filter["Check hosts and deduplicate source links"]
```

The November 25 baseline indexed native PDF text and used original page images for inference. See R10c and R10e below for subsequent OCR and study-site changes. Image embeddings and automatic multi-page follow-up remain proposed. The host checks source identity and valid coordinates. The LE3 evaluation separately measures whether those coordinates contain the requested evidence. [Results and examples](../LE3/results/visual/report.md)

### D4 / R10c · Local OCR for document retrieval

**Implemented.** The indexer recognizes English text locally during PDF ingestion.
SQLite FTS5 ranks the native passage, filename and additional OCR terms together.
OCR terms attach once to the first passage on each page. The client reopens the
original source and checks its digest and index generation before returning
a citation. Text embeddings remain an evaluated alternative.

```mermaid
flowchart LR
  pdf["Operator-selected PDF"] --> native["Native text and page number"]
  pdf --> ocr["Local Tesseract at index time"]
  native --> index["Private SQLite FTS5 index"]
  ocr -->|"Additional search terms per page"| index
  index --> select["Up to four candidate passages"]
  select --> verify["Reopen original and check digest"]
  verify -->|"Explicit question"| model["Tool-free foreground with original page images"]
  model --> cite["Recheck source and resolve citation"]
```

[Setup and transfer](SETUP.md#local-document-retrieval) · [Measured retrieval](evidence/2026-11-28-rag/README.md)

### D4 / R10d · Find diagrams inside a ZIP

**Proposed, December 1.** The baseline is R10c in this working checkout on
`2c32c17`. PDF OCR contributes search terms. A standalone PNG or JPEG can
already be opened by filename, but the index does not include its labels.

```mermaid
flowchart LR
  zip["Selected ZIP"] --> member["Read supported members within existing limits"]
  member --> text["Native passages and captions"]
  member --> fig["PDF page or standalone image"]
  fig --> labels["Local OCR with word positions"]
  text --> index["SQLite search with member, page and region references"]
  labels --> index
  index --> select["Select distinct pages or figures within the evidence budget"]
  select --> pixels["Reopen original, verify digest and render page with figure detail"]
  pixels --> answer["Explicit visual question and cited answer"]
```

First extend OCR to standalone images and associate labels with their positions.
Link available captions and explicit references in the archive to the figure.
Retain full-page context for arrows, legends and captions that cross a crop.
Cache extraction by member digest and extractor settings so that changing one
file only recomputes affected content. Publish the completed index atomically.
Keep a count of files skipped and figures with no searchable labels.

Evaluate on an unseen ZIP using label lookup, same-title figures, arrow
direction and missing evidence. Score retrieval in the existing four-item
budget separately from answer correctness and citation-region accuracy.
For figures missed because their distinguishing feature is entirely visual,
compare page-image retrieval against this baseline before adding a model.

**Codex comparison and voice queries (December 1, design evidence).** In the
public Codex client, fuzzy file search matches paths. The image viewer takes
a selected path and returns image input for a vision-capable model. In our
LE3 trial, the preparation script exported one JPEG and one text file per PDF
page before Codex ran. The trial scored final citations across a batch of
questions. It did not record a ranked candidate list for each question.
[Codex path search](https://github.com/openai/codex/blob/dac56a1ca21a31ce29501061ed7b2a131733e3f7/codex-rs/file-search/src/lib.rs#L501-L529) ·
[Image tool in the trial's CLI version](https://github.com/openai/codex/blob/d27764b82f7118f674371e6d6e76271d9d606edb/codex-rs/core/src/tools/handlers/view_image.rs#L230-L249) ·
[LE3 preparation](../LE3/prepare.py) · [Trial and limits](../LE3/results/report.md)

**Proposed voice behavior.** Search the selected collection on a committed
document question. Preserve the transcript and try a second query for recognized
spoken forms of acronyms found in that collection. For a follow-up such as
“the other arrow,” reopen the last cited page in this conversation if the
reference is clear and its generation still matches. Ask which figure the user
means when two remain plausible. Attach evidence within the four-item budget
and discard the result if the voice turn changes. Measure candidate rank,
correct figure and region, and time from turn commit to first substantive
audio on single questions and follow-ups.

### D4 / R10e · Extracted lecture folders and local study sites

**Implemented in the December 1 working checkout.** Local OCR now covers PDF
pages and PNG/JPEG images. Markdown image descriptions and OOXML figure
labels assist ranking. The proposed position-aware OCR and automatic
conversational figure recall in R10d remain open.

The December 1 test collection pairs four lecture slide decks with the
instructor's teaching guides. The operator selects the extracted folder.
Evaluation questions and expected citations live outside it.

```mermaid
flowchart LR
  folder["Selected lecture folder"] --> index["Local SQLite index of native text, captions and OCR"]
  windows["Native Windows Beemo launcher"] -->|Selected folder, index and lecture tool| pi
  prompt["Current operator request"] --> pi["Local Pi with normal tools and selected folder"]
  pi -->|Lecture question, sheet or site| lookup["Bounded source selection"]
  pi -->|Public question or explicit public clause| brave["Host-authorized Brave lookup"]
  brave --> web["Answer with public source URLs"]
  index --> lookup
  lookup --> pages["Reopen original passages and page images"]
  pages --> claims["Tool-free foreground returns cited claims"]
  claims --> verify["Host checks source identity and citation coordinates or quotes"]
  verify --> qa["Answer with source locations"]
  verify -->|Explicit site or sheet request| html["Local HTML with cropped figures and source pages"]
```

The artifact planner receives a bounded catalogue and the original request.
Each topic can select two files and four evidence passages. The host writes
the HTML and embeds original source pixels. The operator can open the complete
page beside a claim. Semantic support and figure alignment are evaluated
against independent references. Voice playback and IntelligentUI display
are separate delivery decisions.

Selecting a folder adds the lecture tool to the existing Pi session. Pi can
use lecture retrieval, Brave, or both in the same turn. For a mixed request,
the host derives the public search subject from the operator's own words
before calling Brave. A returned page, a previous private message, or a
model-invented query cannot grant that authority.

### D4 / R10g · Native Beemo Files view and voice grounding

The operator chose free browsing. A Files tab beside Agents loads indexed
branches as the operator explores them. Only the question selects evidence.
The second pane follows the current turn, showing the actual ordered document
inputs, including page or line ranges, excerpt text and image references.
Opening a folder has no effect on retrieval or speaker authority.

```mermaid
flowchart LR
  tree[Files tree] -->|Browse one branch| index[(Selected local collection)]
  question[Committed question] --> select[Local relevance check]
  select --> index
  index --> evidence[Bounded original excerpts and pages]
  evidence --> model[Foreground request]
  model -->|Document input receipt| list[Current turn context list]
  model --> answer[Grounded voice reply]
```

The native setup entry point installs the pinned Beemo runtime and verifies
voice assets. A separate benchmark entry point measures retrieval and runs
regressions without microphone capture. Live provider and acoustic results
require their own measurements.

### D4 / R10f · Parent retrieval with BM25 and OpenAI embeddings

The file and context CLIs accept `--hybrid` on index, search, prompt and ask.
The operator selects the collection and explicitly enables hosted inference on
each command that needs it. Indexing sends filenames, child text and available
OCR or captions to OpenAI. A ranked query sends its question parts. The local
client stores 512-dimensional vectors in the same SQLite generation as the
passages and publishes the generation after all embedding batches succeed.

```mermaid
flowchart LR
  q["Question"] --> lex["Local BM25 child matches"]
  q --> embed["OpenAI query embedding"]
  embed --> dense["Local cosine search over stored child vectors"]
  lex --> parents["Rank distinct parents per question part"]
  dense --> parents
  parents --> four["Fuse ranks and interleave up to four parents"]
  four --> reopen["Reopen original page or bounded text section"]
  reopen --> result["Search results or cited foreground answer"]
```

A visual parent is the original page or image. A prose parent groups up to
three adjacent passages from one source. Parent citation IDs reopen through
the usual read, crop and source-revision checks. Original page pixels are
available to the foreground on ask. The embedding input contains text only.
The client uses an exact scan within the existing collection limits.
[Lecture comparison and reproduction](evidence/2026-12-01-parent/README.md)

### Earlier feasibility proposal

**R10 (proposed).** Give an owner an explicit way to select a collection and
read cited evidence from it. Keep personal memory under R3 and spoken delivery
under D1/D2. The first experiment exercises only the solid arrows below.

```mermaid
flowchart LR
  zip["Selected ZIP of known text files"] --> cpu["Local SQLite FTS5 index"]
  query["Keyword query"] --> cpu
  cpu --> loc["Member ordinal, path, digest and line"]
  loc --> read["Reopen original ZIP member and verify excerpt"]
  owner["Owner and chat authorization"] -.-> query
  read -.-> ctx["Budgeted evidence for current question and collection revision"]
  ctx -.-> fg["Configured foreground and existing speech gate"]
```

The trial uses a private temporary directory and a fixed corpus. A product
route would need explicit import, per-owner collection access, resumable work
with resource limits, and citation invalidation when a collection changes.
The target voice checkout also needs selecting before wiring this route into
the terminal. [Trial and remaining gates](DUPLEX_STATUS.md#me4-collection-retrieval-trial)

| Proposed increment | What would qualify it |
| --- | --- |
| Local collection search | Import an explicitly selected ZIP or tree through a bounded, restartable host job. Show coverage, original citations, and sufficient surrounding text in the terminal. Exercise replacement, cancellation, duplicate entries and access from a different owner or chat. |
| Hybrid text search | Compare exact identifiers and BM25 with an independent MiniLM candidate list and reciprocal rank fusion. Use held-out paraphrases, evidence beyond the first model window and questions requiring two documents. Measure the Pi idle and during voice use. |
| Visual and tabular evidence | Add native extraction and structured table calculations, followed by OCR for scans and CLIP for image discovery. Resolve page, crop and cell references. Exact chart claims need inspection of the original and an authorized interpretation path. |
| Conversation and memory | Budget the serialized model input and reserve output space. Recheck owner, turn, collection and memory revisions before use and speech. Exercise correction, deletion, interrupted speech and concurrent ingestion. Keep private evidence out of public lookups. |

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

### D1 · Wake-speaker ownership (November 28 working tree on `2c32c17`)

**R12 · Accepted and implemented in the owner-verified profile.** The client
retains one clean wake recording until deliberate local enrollment. Another
wake cannot replace that candidate. Each verifier decision is fenced against
mute, session end and a change in the capture generation.

```mermaid
flowchart LR
  wake["Committed wake phrase"] --> clean{"Clean single speaker?"}
  clean -->|Yes| candidate["Hold wake PCM in client memory"]
  candidate --> arm["Local operator arms enrollment"]
  arm --> sample["Clean committed enrollment PCM"]
  sample --> match{"Wake matches reference, addressed and unmixed?"}
  match -->|Yes| owner["Verify later turns against enrollment PCM"]
  match -->|No or unknown| reset["Discard samples and require a fresh wake"]
  clean -->|No or unknown| reset
  owner -->|Committed and authorized| controller["Duplex controller"]
```

The loopback verifier remains operator-supplied. [Test evidence](DUPLEX_STATUS.md#november-28--wake-speaker-ownership-and-downloads-retrieval)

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

### D1 · Microphone selection in the installed Windows Beemo window

```mermaid
flowchart LR
  picker[Beemo Settings] -->|Confirm microphone| window[Loopback Beemo host]
  window -->|Optional device identity| saved[Local preferences]
  window -->|Confirmed device identity| session[Window session]
  saved -->|Preselection on launch| picker
  session -->|Re-resolve before capture| device[Local PortAudio input]
  device -->|Existing audio path| voice[Beemo speech session]
```

The Windows installation presents the selector at the start of each window
session. The same controls are available from the Pi workspace Settings button.
Remembering a choice preselects it next time. Confirming a choice records the
device identity in the window session. The existing mic control still governs
capture. A changed selection applies on the next microphone start. The host
rejects unavailable and ambiguous devices. Audio stays on Beemo’s existing
voice path and device identities stay on the host.

A standalone committed microphone check receives a local spoken reply through
the existing playback path. This path bypasses model and tool routing. Playback
failure clears the speaker state while leaving the current microphone state
intact. A capture failure still reports a microphone error.

### D1 and D2 · GPT-Live prototype

**R11 · Implemented prototype, base `2c32c17`.** The operator explicitly selects
`gpt-live-1.1` for a trusted room. The client streams microphone audio directly
to OpenAI and arbitrates one local speaker. Existing rolling recognition and
SmartTurn supply committed turns for local routing and overlap control. A Live
delegation is a hint scoped to that capture. Pi.dev reasoning, the job
supervisor and Brave run through the existing controller. During this
prototype, verified backend replies use the existing synthesis and receipt
path. Live conversation audio and those replies share the same playback lane.
The D1 default deployment and the D2 job lifecycle are the comparison baseline.
[Verification and open qualification gates](DUPLEX_STATUS.md#november-26--gpt-live-11-prototype)

```mermaid
flowchart LR
  mic["Local microphone"] --> capture["D1 · Pipecat capture"]
  capture <--> live["OpenAI GPT-Live 1.1 · audio and delegation hints"]
  capture --> gate["ME3 committed turn and overlap policy"]
  live --> gate
  gate --> route["Local controller · Pi.dev reasoning and Brave"]
  route --> jobs["D2 · local supervisor and Pi.dev worker"]
  jobs --> route
  route --> tts["Configured synthesis for verified replies"]
  tts --> speaker["One client playback lane"]
  live --> speaker
  gate --> speaker
```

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
  win["Windows Beemo idle poll"] -->|Session-scoped supervisor bridge| notice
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

## Project-local BMO and Pi voice diagrams

### D1 · Local BMO voice session

```mermaid
flowchart LR
  mic[Mic] --> asr[Deepgram]
  asr -->|Revisions, settled words and endpoint time| turn[Local turn controller]
  mic --> local[Silero VAD and SmartTurn]
  local --> turn
  local -->|Speech onset pauses playback| tts
  turn -->|Finalized stop clears buffered audio| tts
  turn -->|Committed standalone wake| greeting[Cached local greeting]
  turn -->|Committed request| pi[Project Pi session]
  turn -->|Reply still pending after 160 ms| cue[Brief acknowledgment tone]
  pi <--> model[OpenRouter]
  pi --> tts[Local BMO Piper]
  tts --> speaker[Interruptible speaker]
  greeting --> speaker
  cue --> speaker
  pi --> jobs[Local job supervisor and workers]
  pi -->|Operator computer-use session| desktop[Local desktop helper]
  desktop -->|Approved input| app[Selected app]
```

Deepgram proposes segment ends after 250 ms of quiet. A standalone wake can
use a matching segment final after 240 ms of local quiet. A completed question
can use it after 400 ms with SmartTurn confirmation. The segment must cover
the latest voiced frames, including any resumed speech. Other complete turns
retain the grace period for a second clause and can request a provider flush.
While the user speaks, the client opens one standby ASR connection. Only
the active connection receives audio. The standby takes over after the prior
turn has finished or been discarded. We trim
leading quiet from greetings and keep the local voice warm for spoken answers.
The 85 ms acknowledgment uses the same speaker and yields to resumed speech
or an available reply. Mid-clause speech cues require explicit overlap mode.

If SmartTurn holds the floor, a full second of local quiet can corroborate a
settled sentence. The settled words must cover the last speech and match the
current transcript. A closed sentence has terminal punctuation or a matching
provider endpoint with a non-dangling word ending. Resumed speech restarts the
quiet interval. A late change to the final prevents dispatch on this path.
The loopback routing test uses a fresh draft-only supervisor store. Live mic
authorization, spoken approvals and ordinary course playback retain their
existing gates.

### D2 · Integrated result-return policy

```mermaid
flowchart LR
  saved["Verified result for this owner and revision"] --> choice{"Return preference"}
  choice -->|"Ask first"| explicit["Wait for an explicit request"]
  choice -->|"After topic"| wrap["Wait for committed topic wrap-up"]
  choice -->|"Default"| gate["Quiet floor, owner, revision and cooldown checks"]
  wrap --> gate
  gate --> notice["Brief notice and playback receipt"]
  explicit --> report["Requested report with clause receipts"]
```

The foreground can change a return preference while a job runs. The delivery
controller checks it again before playback. Revising the job starts a new
delivery record. The earlier candidate and benchmark notes below describe the
behavior at their dated revisions.


### D3 · Continue the conversation or steer a job

```mermaid
flowchart LR
  turn[Committed turn] -->|Conversation| thread[Current Pi conversation]
  turn -->|Live Deepgram stop current task| cancel[Local host checks mic and active utterance]
  cancel -->|Current job ID and revision| job[Local supervisor]
  memory[Private cross-chat memory] -->|Fresh chat or explicit recall| thread
  profile[Private USER.md] --> thread
  thread -->|Website brief and user-supplied copy| site[Pi website worker]
  thread -->|Website needing timely public information| evidence[Scoped live Brave research]
  evidence -->|Current sources and excerpts| site
  site --> verify[Offline desktop and mobile verification]
  verify --> zip[Local GitHub Pages ZIP]
  thread -->|Question about active work| status[Local job status]
  thread -->|Requested edit and job revision| job
  thread -->|Known stable fact or context answers it| speech[Short spoken answer]
  thread -->|Request to do work, including 'Can you ...'| task[Pi handles or delegates the request]
  task -->|Delegated software troubleshooting or code review| debug[Local reviewer: systematic-debugging by default]
  thread -->|Uncertain or changing public fact| search[Live lookup: idle speaker says Searching.]
  search --> answer[Brave Answers]
  answer -->|Answers unavailable on plan| web[Brave Web Search]
  thread -->|Request to browse results| web
  web -->|Requested links| ui[IntelligentUI]
  answer --> summary[Foreground model writes a one- or two-sentence sourced summary]
  web --> summary
  summary --> speech
```

Pi can use public evidence from the current and preceding two exchanges. Older
chats supply context on request. A normal follow-up uses the conversation already
on the current branch. Edits carry the existing job ID and expected revision.
A new revision retains outstanding notification intent and runs under the same
supervisor. Selected portfolio facts still use the publication review flow.
After a lookup, the host voices the model’s lead summary, not a pointer to Pi.
Requested links stay in IntelligentUI. If the search cannot verify the answer,
BMO says so aloud.

### D3 / R10 · Implemented Pi handoff and GitHub Pages publication

On the BMO working tree based on `6b6bf3c`, a completed website has a local ZIP.
R10 adds a public destination for an explicitly selected revision.

```mermaid
flowchart LR
  request[Current request] -->|Work beyond the foreground| worker[Local Pi.dev worker]
  worker --> verify[Verified website revision]
  verify -->|Current explicit push or publish to OWNER/REPO| gate[Check signed-in account, ownership and write permission]
  command[Native /me3 push or publish REPO] -->|Resolve account and latest website in this chat| gate
  gate -->|Verify manifest and recheck revision| git[Temporary local Git repository]
  git -->|Non-force git push| github[GitHub bmo-pages branch]
  github -->|Publish request only| pages[Configure Pages through gh]
```

The explicit, destination-bound request is the authorization for an account-owned
push. There is no second terminal or web dialog. The host checks `gh api user`
and the canonical writable repository; login alone never triggers a push. Workers
cannot upload files. Only the verified site snapshot goes into Git, not the
project worktree. Plain push leaves Pages settings alone; publishing also sets
its source. An unchanged snapshot reuses its commit.

### D3 / R11 · Implemented live website canvas

```mermaid
flowchart LR
  voice[Portfolio research request] --> pi[Pi research worker with Brave]
  pi --> review[Operator selects sourced facts] --> site[Website job and revision]
  site -->|Draft HTML| renderer[OpenIntelligentUI] --> embed[Sandboxed canvas iframe]
  site -->|Verified site bundle| embed
  site -->|Same approved revision| pages[R10 GitHub Pages publication]
```

**R1 · Spoken stop controls (November 21, based on `main@be89121`).** D1 pauses
audio at speech onset. A finalized standalone “stop” clears buffered audio and
invalidates old speech requests, even when the word is too short to confirm
speech over the speaker.
Both stop commands end silently. D3 accepts “stop current task” for cancellation
only from the live Deepgram microphone path after near-end speech, a matching
final and a local commit. The supervisor selects this chat’s running job, or
its first queued job if none has started, and checks its revision. A completed
job keeps its result. Interim words, model output and replay audio have no
cancellation authority. [Verification](DUPLEX_STATUS.md)
