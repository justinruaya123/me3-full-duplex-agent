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
