## Local index migration

The managed intake compares the encoder, tokenizer and extraction/chunk layout
fingerprints on refresh. It builds beside the current SQLite index, checks the
new build and source snapshot, and publishes by file replacement. A failed
rebuild leaves the previous published generation readable. Lexical browsing of
older indexes is supported. A hybrid query with a different encoder requires a
rebuild. Native text offsets address UTF-8 in the decoded, LF-normalized file
(or the one-based extracted page). OCR offsets address the separately hashed
page OCR and must be labeled OCR.

For an operator-managed rollout, stop the watcher and use a **new private
cache directory** for the candidate index. Run the existing intake command with
the same source and installed model paths and the new cache path:

```sh
python -m integrations.me4.files_intake "$ME4_FILES_DIR" "$candidate_cache" "$ME4_FILES_MODEL_DIR"
```

After verifying retrieval with the new generation, point the managed launcher’s
`ME4_FILES_CACHE` at that directory. To roll back, stop the launcher and select
the previous checkout and its preserved private cache together. Generation-bound
citation handles and delivery grants must be minted again after either switch.

On the development Mac, a synthetic mathematical input run against the installed
pinned MiniLM ONNX model generated four children (229, 229, 229 and 71 actual
tokenizer tokens including specials and title). Its final negative pressure
qualification was retrievable. This checks local ingestion and lookup only.

### Original-source and SQLite qualification

SQLite 3.50.4 on the development Mac used one filesystem writer lock per
collection. The writer builds a new private rollback-journal database, commits
and runs SQLite quick_check, then closes it and replaces the target. Published
readers open read-only. No process owns a WAL checkpointer. Publication refuses
a target in WAL mode or with a journal sidecar. A hard process exit before
replace preserved the old generation. The next locked build removed only its
own staging namespace. A real SQLITE_FULL result, induced using the scratch
database's max_page_count, also preserved the old readable generation.

A synthetic Mac stress run performed 50 builds using two writer threads while
four readers attempted 400 independently reopened packet releases. 233 completed
with the same generation and 167 failed closed on replacement. There were no
other exceptions. These counts depend on scheduling. Linux and Windows process,
filesystem and device behavior were not exercised by this run.

The separate scoped retrieval replay uses the frozen local fixture and the
pinned model. Run from the installed checkout with this command.

```sh
python -m benchmarks.voice_rag.packing_eval --model .local/files-model
```

Across the 64 standalone holdout questions there were 80 required source
occurrences. Candidate recall was 66/80 at four and 68/80 at ten. The packed
source and answer-span counts were each 64/80. Repeating each search gave the
same packet contents 64/64 times. Reopening those selections for release took
0.639 ms median and 5.078 ms maximum in this run. The small synthetic documents
and warm filesystem cache do not establish latency for larger private PDFs.
These figures exclude conversational follow-ups, playback, provider judgment,
and physical device qualification. Production role/support decisions still
require inspection of the actual selected evidence.
