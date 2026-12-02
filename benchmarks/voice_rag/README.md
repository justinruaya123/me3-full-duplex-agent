# Offline voice-first document qualification

Use the installed project Python with the reader and embedding extras, a Rust toolchain
with the locked crates available and the pinned local MiniLM directory. These runners
create temporary synthetic source folders and indexes. The frozen manifest defines two
development and sixteen holdout families, four evidence parents, a 2,400-token cap,
a one-percentage-point quality margin and a 10% audible-onset margin. Gold answers and
questions live outside the source folders. See the [manifest](manifest.json).

## Reproduce the matched Mac/Linux replay

Run from the candidate checkout. Select the installed interpreter before running these
commands. Set `ME4_FILES_MODEL_DIR` if the installed model is outside `.local/files-model`.
The local clone provides an isolated baseline reader and executable. The output path is
printed at the end. No live provider or device is required.

```sh
set -e
trial=$(mktemp -d)
model=${ME4_FILES_MODEL_DIR:-"$PWD/.local/files-model"}
git clone --quiet --local --no-hardlinks --no-checkout . "$trial/base"
git -C "$trial/base" switch --quiet --detach b66d1e12a734a278d7eb6c8d85d72a8c3277df23
cargo build --manifest-path "$trial/base/Cargo.toml" --release --locked --offline --target-dir "$trial/base-target"
cargo build --release --locked --offline --target-dir "$trial/candidate-target"
python benchmarks/voice_rag/run.py --checkout "$trial/base" --model "$model" --output "$trial/baseline.json"
python benchmarks/voice_rag/run.py --checkout . --model "$model" --output "$trial/candidate.json"
python benchmarks/voice_rag/conversation.py --checkout "$trial/base" --bmod "$trial/base-target/release/bmod" --model "$model" --output "$trial/conversation-baseline.json"
python benchmarks/voice_rag/conversation.py --checkout . --bmod "$trial/candidate-target/release/bmod" --model "$model" --output "$trial/conversation-candidate.json"
python -m benchmarks.voice_rag.paired "$trial/conversation-baseline.json" "$trial/conversation-candidate.json"
python -m benchmarks.voice_rag.packing_eval --model "$model"
python -m benchmarks.voice_rag.visual_eval --model "$model" --output "$trial/visual.json"
python -m benchmarks.voice_rag.cancellation --count 100 --output "$trial/replacements.json"
printf '%s\n' "$trial"
```

For a separate instrumented replay, append `--trace-output "$trial/stages.jsonl"` to
the candidate conversation command and select a fresh output filename. The trace
records opaque turn and span identifiers, source digests, path choice and
monotonic software timestamps. It omits private text and audio. The conversation
runner passes typed events to a real Rust process, admits the host's result, and
simulates completed or interrupted delivery. The baseline uses an extractive
generator fixture. The candidate uses its local extractive composer. The scorer
checks attribution and exact spans in the presentation that Rust accepted. Each
interrupted version answer is followed immediately by its vague follow-up.

Separate commands cover the Pi load/PCM harness, locally supplied ViDoRe data,
and native Beemo assets. ViDoRe requires the versioned page packs, ID maps, queries
and relevance judgments. A two-page adapter fixture does not measure the 533-query set.
The portable Beemo command requires the preinstalled BMO voice, lecture PDFs, their
index and locked Node dependencies. For its `ME3_BMO_DIR` select the already installed
directory that contains the pinned voice and config.

```sh
python -m benchmarks.voice_rag.vidore --help
python -m unittest discover -s benchmarks/voice_rag -p 'test_*.py' -v
python beemo/benchmark.py --host-fixtures --source "$ME4_FILES_DIR" --cache "$ME4_FILES_CACHE"
```

See [concurrent digital load and on-device commands](QUALIFICATION.md),
[Pi hardware and acoustic procedure](../../docs/RASPBERRY_PI_TESTING.md) and
[measured results and limitations](../../docs/evidence/2026-12-03-voice-rag-pi5/README.md).
