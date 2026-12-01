# ME4 replacement trial on Windows

The starting checkout was the working tree at
`2c32c17c85d572471400ef8287cf4d257f651ed4`. It already contained modified
ME3 sources, Beemo, the LE3 corpus and evaluation, and local evidence. The
trial used that tree in place on `codex/me4-modular-voice-rag`. Local changes
and private environment files remain in the checkout. The branch name alone
does not reproduce the uncommitted tree.

The Windows release starts through `python beemo/setup.py` or
`.local/bmod-target/release/bmod.exe window`. Use
`python beemo/setup.py --legacy` for the previous Pi terminal. The Rust
session and adapter boundaries are shown in [architecture review D5](ARCHITECTURE_REVIEW.md)
and the [provider contracts](PROVIDER_CONTRACTS.md).

## Environment and regression inputs

- Windows x64, Python 3.13.14 in the installed Beemo environment, bundled
  Node 24.13.0, Pi.dev 0.84.2, Hermes 0.22.3 and Rust 1.100.1 using the
  Windows GNU linker. This checkout has its own rustup toolchain override.
- Setup verified the selected eight PDFs and reused all twelve Beemo cues.
  The installed index reported 262 pages. The original four-PDF LE3 corpus
  and all thirteen evaluator questions matched the frozen fixture.
- The Beemo ONNX and configuration matched the original pins. The model's
  native rate is 22,050 Hz and playback is mono PCM at 24,000 Hz. Piper
  1.4.2, ONNX Runtime 1.32.0, the phonemizer fingerprint, asset sizes,
  hashes and redistribution status are in [the model lock](../models.lock.json).
- Replaying the original evaluator with `--no-ocr --baseline-only` on
  `LE3/corpus` recovered all required pages for 4 of 13 questions and
  8 of 23 evidence roles. This is a retrieval measurement. The historical
  OCR figure of 7 of 13 has not been remeasured with this setup.

## Trial evidence

| Exercise | Observed result |
| --- | --- |
| Foreground | The configured Pi login answered a typed greeting. An explicitly selected OpenAI Responses model produced a grounded CNN lecture answer. One typed question took 5.37 s end to end, including process startup. |
| Delegated workers | Both the installed Pi.dev worker and the installed Hermes worker completed a two-word draft through the console. The operator could retrieve the completed result with `/read`. Hermes used an explicitly selected OpenAI inference endpoint and exited cleanly after `/quit`. |
| Existing window | Headless Chrome submitted a diagram question through the Beemo terminal. The Files pane showed a reopened CNN PDF and decoded the original page image. The layout fit a 390 px viewport. |
| Digital speech | Piper synthesized a question. The Deepgram, Silero and SmartTurn input path emitted one onset, five partials, one final and one commit. The Rust session accepted the commit, the grounded model answered, and Piper produced 704,958 bytes of mono 24 kHz answer PCM. The stages used a recording and an output buffer. |
| Native Live | The authenticated WebSocket accepted session startup and closed cleanly with media disabled. The same console switched to Live and back to cascaded with the microphone closed. Deterministic tests covered late transcript fragments and stale delegation IDs. |
| ARM64 | The Rust release binary cross-linked as an AArch64 Linux ELF for the Pi 5 Cortex-A76 CPU using Zig. The generic GNU target attempt hit an unsupported Cortex-A53 linker flag. The A76 build used a target-specific linker wrapper. No Pi 5 or Hailo hardware executed the application. |
| Rust tooling | Rustfmt and Clippy ran on the workspace. The user-level Serena MCP connected from Codex and resolved the Rust `Session` symbol in `src/lib.rs` through rust-analyzer. The VS Code rust-analyzer extension was already installed. |

## Automated checks

The table compares the original Windows checkout with the installed replacement.
Both Python runs used the native Windows environment with the bundled Node on
`PATH`. Counts include skipped cases in the totals.

| Command | Original checkout | Replacement |
| --- | --- | --- |
| `python -m unittest discover -s tests -v` | 423 total, 296 passed, 18 failures, 107 errors, 2 skipped | 433 total, 328 passed, 18 failures, 85 errors, 2 skipped |
| `python -m unittest discover -s tests -p '*v1.py' -v` | 393 total, 270 passed, 17 failures, 104 errors, 2 skipped | 403 total, 302 passed, 17 failures, 82 errors, 2 skipped |
| `node --test tests/*.test.mjs` | 39 total, 37 passed, 2 failed, 0 skipped | 39 total, 37 passed, 2 failed, 0 skipped |
| `python -m unittest discover -s tests -p '*me4*v1.py' -v` | Added during trial | 10 passed, 0 failed or skipped |
| `cargo test --workspace --locked` | Added during trial | 5 passed, 0 failed or skipped |
| `cargo fmt --all -- --check` and `cargo clippy --workspace --all-targets --locked -- -D warnings` | Added during trial | Both passed |
| `python -m me3.duplex_demo` and `python -m compileall -q me3 tests integrations` | Both passed | Both passed |

The final Python failure and error lists contained only cases that already
failed at baseline. Twenty-two prior errors cleared in the installed environment.

The outstanding Windows cases include existing POSIX-only filesystem flags,
shell and process-group expectations. The two Node failures cover the legacy
startup tool fixture and symlink refusal on Windows. The two Python skips
cover unavailable Tesseract OCR and a standalone Pi executable in a legacy test.
The bundled Pi worker was exercised separately above.

## Open release gates

Physical microphone and speaker timing, echo and double-talk, native Live
media quality, Pi 5 memory and thermal behavior, Hailo inference, crash-safe
delivery replay and a sustained soak remain unmeasured. A single digital
turn supplies no latency distribution or comparative voice-quality score.
The trial reused the Python SQLite index and job supervisor. A Rust storage
rewrite, optional model installer, equivalent branch navigation across
harnesses and semantic accuracy scoring for the generated answers remain
outside the measured implementation.
