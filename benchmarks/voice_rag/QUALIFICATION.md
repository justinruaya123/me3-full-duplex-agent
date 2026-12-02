# Local concurrent qualification

Run from the repository root with the installed Beemo environment, the
`file-embeddings` extra, and the benchmark dependency `psutil`. Provide an
existing pinned model directory. The workload creates a temporary synthetic
corpus and cache. All retrieval, inference, intake, telemetry and PCM handling
stay on the local host.

```sh
python -m unittest benchmarks.voice_rag.test_qualification -v
python -m benchmarks.voice_rag.qualification --profile smoke --model .local/files-model --output /tmp/rag-smoke.json
python -m benchmarks.voice_rag.qualification --profile pi5-30m --model .local/files-model --output /tmp/rag-pi5-30m.json
```

The profiles run for 8 and 1,800 seconds after model warmup and initial index
publication. Use `--duration-seconds` to change the measured window and
`--sample-seconds` to change the one-second resource sampling interval. To
compare two ONNX threads, use the identical command with
`ME4_RAG_ONNX_THREADS=2` and a separate output file. The report includes
the revision, runner digest, effective settings, expected model asset hashes,
initial corpus hash and runtime versions.

### Workload

The query worker runs real local MiniLM hybrid retrieval, packs evidence, and
reopens the source for verification. A separate managed intake worker indexes a
changing synthetic calibration file alongside eight stable source documents.
Search and software playback hold the existing priority gate between intake
batches. `overlap_frames` counts actual 20 ms PCM reads while both operations
are outstanding, including times the intake worker has yielded. Per-process CPU
samples show work done during each sampling interval.

The digital source supplies 24 kHz mono PCM16 in 60 ms blocks. The software
playback callback reads 20 ms frames from the production bounded PCMBuffer for
400 ms in each one-second cycle. Its report includes bytes consumed, checksum,
queue capacity usage, missed callback deadlines, short reads filled with
silence, and bytes flushed at each burst end. Physical audio, TTS, ASR, image
rendering and OCR are outside this text and digital PCM workload.

A synthetic native stall enters a real query process near the start, then every
30 seconds. The host revokes it after receiving a local file signal from the
blocked operation. The report includes synchronous revocation time and the
observed process-exit time with a 3 ms polling interval. Subsequent requests
retain their ordinary deadline during process restart and model warmup. All
finished query failures remain in the denominator. Active operations at the
measurement boundary are counted separately. A p95 is emitted only for at
least 100 supported, successful query observations.

### Device and resource evidence

The `resources` series includes per-process RSS, cumulative CPU seconds,
interval CPU percentages, summed RSS, summed interval CPU, queue depths and
observed retired processes. Percentages use 100% per fully busy logical CPU.
The sum covers the runner and the observed intake/retrieval processes. RSS
sums can count shared pages more than once. Compare series after warmup and
around restarts to inspect any growth. The cleanup section checks observed
worker identities and compares host descriptors or handles before and after
the run. A short smoke can demonstrate cleanup and concurrency. A 30-minute
on-device run is needed for the sustained-load assessment.

On Linux, a recognized CPU/SoC thermal-zone sensor supplies degrees Celsius.
On a detected Raspberry Pi, `vcgencmd get_throttled` supplies its raw firmware
bitmask when the installed command is available. Zero means that the measured
mask was zero. Null means the runner could not measure it. Optional
`--hardware-manifest PATH` accepts a local JSON object with short string fields
as in this example. Fill it with the actual setup.

```json
{"board":"Pi 5 4 GB","cooling":"active cooler","power":"operator-specified supply","storage":"operator-specified medium","audio_input":"microphone model","audio_output":"speaker model","hailo":"none"}
```

The CLI exits unsuccessfully if it fails to demonstrate supported retrieval,
publication during the measured interval, overlap with digital playback, or
cleanup of observed workers. Review individual failures, resource samples,
thermal data and queue metrics before evaluating a performance gate.
`device_audio_underruns`, `acoustic_capture` and
`substantive_audible_onset_ms` remain null. Qualifying those gates requires a
separate physical device run and synchronized capture.
