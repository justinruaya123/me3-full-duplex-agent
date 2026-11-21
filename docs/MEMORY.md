# Lightweight personalized runtime memory

ME3 has an **opt-in, local, dependency-free text memory** for the voice/text
agent. This is separate from the Pi coding assistant's `pi-memory` extension.
It needs no vector database, embeddings, third LLM, or extra service.

The November 18 deployment keeps ordinary notes and conversation history private.
Publication requires an explicit owner edit in the **Public-approved bio** section
of the owner's profile. Upgrading creates empty new SQLite tables and leaves
existing notes private.

## Enable and use

In the ignored operator `.env`:

```sh
ME3_MEMORY_ENABLED=1
ME3_STATE_DIR=.local/runtime
```

Start the existing entrypoint with `./scripts/me3.sh console` or
`./scripts/me3.sh voice`. Keep the same state directory across launches.
Memory is created at `<ME3_STATE_DIR>/memory.sqlite3`, with mode 0600, alongside
(not inside) the existing job database. The default state directory is ignored
by Git. An alternative state directory must be kept private and out of Git.
The feature is off by default in other checkouts; invalid enable values fail
explicitly. No old coding-agent sessions or conversations are imported.

Use the **same trusted owner label** when reconnecting. The console defaults to
`local-operator`. In voice mode, the local operator's `/enroll OWNER` binds that
label after wake and independent verification. A spoken name is not identity,
and a returning speaker still needs fresh session ownership. Using different
labels intentionally creates separate memories. These labels are not strong
sensitive-action authentication; the host operator can access the database.

### Conversation and personalization

With memory enabled, accepted, committed user turns are retained automatically.
Only assistant clauses with confirmed software playback receipts are retained;
generated text, cancelled/unknown playback, partial ASR, bystanders, wake and
enrollment audio are not conversation memory. A receipt is not acoustic proof.
No audio or speaker reference is saved by this feature.

Long-term personal facts and project descriptions are **explicit**, not inferred
by a background model. For example, say:

```text
Remember that I prefer concise answers
Remember that I am working on a painting portfolio
What do you remember about me?
What did we discuss about the portfolio?
Recall portfolio
```

The first two create notes with announced `fact-...` keys. Normal conversational
questions receive bounded retrieved context through the selected foreground
model. Both the foreground and `/recall` search the current conversation and
the owner's two most recently closed sessions with recorded conversation.
Another open session is excluded. Explicit notes and project decisions stay
available until edited or forgotten. `recall QUERY` is a provider-independent, deterministic history listing;
it returns historical data, not a claim of current task completion.

For named notes, corrections and projects, use the trusted console syntax:

```text
/remember preference = Keep explanations concise
/project portfolio = A painting portfolio with a purple palette
/project portfolio = The palette is now green
/memory
/recall portfolio
/forget preference
```

Replacing a key updates the existing note, rather than adding another copy.
The spoken project form is `remember project NAME: DETAILS` (the recognized
text must contain the colon). You can also say `forget memory KEY`.
Memory commands and their displayed contents are not themselves archived, so
forgetting a note does not immediately rediscover its original save command.

### Owner profile and project vocabulary

Use `/profile` to read the three sections and current version. Save a field
with `/profile SECTION KEY = VALUE`. The client writes the versioned Markdown
file atomically to `.local/owners/<owner-id>/USER.md` with mode 0600. Owner
directories use mode 0700. A custom state directory keeps profiles in its
`owners/` subdirectory. Non-path-safe owner labels use a deterministic digest.

```text
/profile public name = Ana Reyes
/profile public bio = I make ceramics in Baguio.
/profile private response style = Keep answers short.
/profile vocabulary stoneware = vitreous ceramic
/profile forget public bio
```

Each project or task has its own history of explicit aliases and decisions.
A read returns the current value. An explicit history query includes superseded
versions and the session that supplied each one. Multiple matching scopes
require clarification.

```text
/alias project/orchid clay = Japanese stoneware
/decision project/orchid glaze = Blue celadon
/history project/orchid glaze
/forget project/orchid glaze
```

### Tasks during the same voice session

Keep talking while using existing explicit job commands, for example:

```text
/profile public bio = I paint coastal landscapes.
/site build my portfolio website
What did we decide about my portfolio?
/jobs
/status JOB_ID
/result JOB_ID
/revise JOB_ID change the portfolio layout
```

The foreground receives relevant saved text plus up to eight recent **current,
owner-filtered** job IDs, revisions, requests and statuses. Job truth still comes
from the durable job store, never a remembered claim. Retrieval does not switch
focus, deliver a notice, authorize work or replay a task.

The host selects a worker context within the existing 2,500-character budget.
A draft can receive relevant approved fields, scoped aliases, and the current
decisions in that scope. A website receives only relevant public-approved
profile fields alongside the owner's explicit task. The host asks for missing
bio or explicitly requested contact fields before queuing a personal site.
On each revision the website must pass host syntax checks, desktop and mobile
Chromium rendering, navigation target and overflow checks, and a visible-content
check for supplied public fields. The browser uses an isolated, offline context.
Each website revision gets a fresh Pi session and the host's bounded brief.
For ordinary sites the brief retains the original goal and the owner's ordered
changes. The host rechecks file hashes before including the preceding verified
source when it fits the worker budget. Larger sites receive a manifest reference
and an explicit instruction to rebuild from the brief. Old receipts without a
privacy classification, incomplete builds, and artifacts that used profile
fields cannot supply source. A personal checkpoint retains presentation choices
and re-reads the current public fields at each revision.

For an about-me site, the worker receives the public fields and recognized
presentation choices such as blue, dark, minimalist, grid, or serif. Unrecognized
free-form personal details require an explicit profile edit. The verifier checks
the initially rendered visible text against approved facts and neutral navigation
labels on both viewports. These samples cannot establish arbitrary future
JavaScript behavior. Use `/preview JOB_ID` to open the verified revision on loopback.

## Privacy and forgetting

- `/memory off` or `turn memory off`: pause this owner's retention and retrieval;
  saved data remains. Ordinary in-session conversation still works.
- `/memory on` or `turn memory on`: resume. Does not restore deleted records.
- `/forget KEY` or `forget memory KEY`: delete a note and archived messages
  containing its literal value, case-insensitively.
- `/memory clear` or `forget all memories`: delete this owner's profile, notes, project records,
  conversation messages and session metadata, then pause memory. Other owners
  are unaffected. Use `/memory on` to start remembering again.
- Replacing/forgetting notes or changing memory settings clears rolling context
  and fences in-flight foreground output in that owner's memory-enabled sessions.
  A digest of the context used for each dependent job lets the host fence
  affected revisions after a correction, pause, or deletion. Independent work
  continues. Opted-out sessions cannot retrieve memory.

**Deletion limits:** literal matching cannot find every paraphrase or derived
fact. Use `/memory clear` for the whole conversation archive. Job requests,
artifacts, worker harness sessions, operator backups and data already sent to
an inference provider are separate records and are not erased by these commands.
The host can stop a dependent local job and withdraw a pending result. SQLite
secure deletion is enabled, but this is not a forensic-erasure guarantee.

Do not store passwords, tokens or other secrets. Local storage is not encrypted.
Retrieved text is sent to your already-configured inference provider as context;
"local memory" describes storage/orchestration, not local-only LLM inference.
Nothing is sent to a new memory provider. Disabling `ME3_MEMORY_ENABLED` stops
using memory but does not delete its database.

## Bounds and evidence

Per owner, the default bounds are **64 notes, 64 profile fields, 64 scoped record versions, 32 sessions and 256 messages**.
Each note has a key of at most 64 and a value of at most 1,000 characters.
Archived messages keep at most 4,000 characters with an explicit truncation
flag. Old conversation/session records are evicted; the note limit requires
explicit deletion rather than silently losing saved personal facts.

Retrieval uses simple keyword overlap and recency, not semantic understanding.
Foreground memory context is capped at 7,500 JSON characters; worker note
context at 2,500. It is not an exhaustive transcript or perfect recall. There
is no automatic summary or inferred personality profile. Existing transcript
revision, queue and session-renewal limits are preserved; persistent memory
survives renewal without requiring a single unbounded model context.

Course-profile sessions explicitly opt out, even in a memory-enabled runtime.
The regression suite checks restart recall, owner isolation, accepted-only text,
playback uncertainty, corrections/deletion, long-session retrieval, independent
jobs, personalized static builds, opted-out sessions and storage failure paths.
These are fixture-inference/control tests plus local SQLite/static-build checks,
not live voice, provider, acoustic-latency or target-hardware qualification.
See [DUPLEX_STATUS](DUPLEX_STATUS.md) for exact verification counts.
