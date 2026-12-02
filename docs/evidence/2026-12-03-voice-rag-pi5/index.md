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

After verifying retrieval with the new generation, point the launcher’s
`ME3_LECTURE_CACHE` at that directory. To roll back, stop the launcher and select
the previous checkout and its preserved private cache together. Generation-bound
citation handles and delivery grants must be minted again after either switch.

On the development Mac, a synthetic mathematical input run against the installed
pinned MiniLM ONNX model generated four children (229, 229, 229 and 71 actual
tokenizer tokens including specials and title). Its final negative pressure
qualification was retrievable. This checks local ingestion and lookup only.
