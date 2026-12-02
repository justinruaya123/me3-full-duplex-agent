## Image-only local retrieval replay

On the development Mac, Tesseract processed six generated PNGs with no
native text. Four showed a sensor identifier and threshold. Two diagrams
had identical NORTH/SOUTH labels and opposite arrows. The scorer and
questions stayed outside the image source directory. The typed Python host
used the installed pinned MiniLM, its normal retrieval subprocess, original
source verification and local extractive output. No model evidence transfer,
public lookup, vision provider or audio output was used.

| Track | Actual result |
| --- | --- |
| Four similar identifiers with signed thresholds | 4/4 answers named the correct source, identified the text as OCR, and retained the exact ID, sign, quantity and unit. |
| Two absent identifiers resembling present ones | 2/2 returned no_match. |
| Two image-only arrows with opposite directions | 2/2 returned visual_unavailable. Neither outcome asserted an arrow direction. |

Across eight scripted turns the scorer counted zero unsupported answers.
The quantities were −12 kPa, 19 kPa, −41 mV and 63 mV. Clean, large printed
labels make this a narrow extraction and abstention check. It measures
neither noisy real-world OCR accuracy, image understanding, acoustic
delivery nor Raspberry Pi performance.

The [machine receipt](visual-supplement.json) records per-case results,
platform, OCR/library versions and corpus and encoder fingerprints.
Reproduce with an installed checkout, Tesseract English and pinned local
MiniLM, writing to a fresh output path.

```sh
python -m benchmarks.voice_rag.visual_eval --model .local/files-model --output /tmp/beemo-visual-replay.json
```

## Opted-in arrow direction

With `ME4_RAG_MODEL_EVIDENCE=1`, an explicit question about the cardinal
direction of a single arrow can use the configured image-capable foreground.
The host sends one verified, uncropped page image, the question, and a unique
inspection ID bound to the turn, packet, span, source digest and image digest.
The model can return left, right, up, down, or unclear. The host constructs
the speech and attributes the observation to the vision model. It reopens and
rerenders the same physical page at release, and rejects a changed source,
span or image. The grounded wrapper carries a derived record and its existing
source handle. Ordinary source claims and calculations keep their own checks.

The local typed-host tests used an image-reading fixture that examined the
actual JPEG pixels. Reversing the arrow changed its attributed answer on
both trials (2/2). The tests rejected a stale inspection ID, extra or invalid
model fields, a changed original, a mismatched page-image digest and an
unclear result. A separate test ran the real Pi foreground RPC adapter
against a local fixture process: the image-capable selection sent the exact
JPEG attachment, and a text-only selection rejected the request. No live
vision provider was contacted. These fixtures verify transport and admission;
the selected provider's accuracy on real diagrams remains unmeasured.

The standard local-only profile still abstains on both arrow fixtures.
Questions about endpoint labels, angles, multiple distinct pages, or an
unclear arrow require more evidence or a different supported inspection.
The direction is a model observation, with no claim of independent geometric
measurement.
