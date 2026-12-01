# Illustrated lecture material trial

The selected collection comprises four slide decks and their official teaching
guides for MLPs, CNNs, RNNs and Transformers. The public upstream index links
separate notebooks in its Code column. The test collection uses the eight PDFs
from the Slides and Teaching Guide columns. The selected rows do not supply
DOCX or PPTX documents. Format coverage for those files belongs to the separate
local fixture tests. [Pinned upstream course index](https://github.com/roatienza/Deep-Learning-Experiments/blob/e9521c333a69c9ee9d0ab275124f4e824981bb21/README.md#L14-L17)

## Reproduce the corpus

Run from the project root in an installed checkout with Internet access and
`curl`. Existing matching files are reused. The loader refuses different
bytes at a selected destination. The family and document-role folders form
part of the citation paths used in this test.

```sh
python3 docs/evidence/2026-12-01-lecture/load.py
./scripts/me3.sh files index .local/lecture-source
```

The [manifest](sources.json) pins all 23,224,517 bytes. The slides contain 130
pages and the teaching guides contain 132. A PDFium pass over every guide page
found zero nonempty native text layers. The course authors supplied image-only
guides and their writing is visible in the page renders. The independent
[case file](cases.json) stays outside the indexed directory.

## Score an answer or website

Save each question's plain JSON result under its case ID in the trial folder,
as `qa-cnn-orange.json` or `qa-attention-cat.json`. Pass the local HTML path to
check the website. The optional cache argument repeats the searches on a
specific installed index. A replay reports the current ranking and must be
distinguished from the actual evidence given to a past answer.

```sh
.venv313/bin/python docs/evidence/2026-12-01-lecture/evaluate.py \
  --answers .local/lecture-trial --cache .local/file-index \
  --site /path/to/generated-site.html
```

For each diagnostic question, two independent roles require a specific
source slide and a specific teaching-guide page. Boxes use 0–1000 coordinates
from the top left of the original page. For each role the evaluator takes the
best intersecting box on the correct page and uses an IoU threshold of 0.30,
following the earlier LE3 convention. A semantically correct answer can still
miss a location. Check prose and original pixels separately.

For the website, the original PDF hashes must match the corpus manifest, and
each displayed source page and optional detail crop must match fresh renders from the
declared page and region. Page and crop matching measures source identity.
Whether the displayed diagram supports its description requires visual review.

## Observed diagnostic results

In a native-text-only replay, each slide ranked first, but the scanned teaching
guides were absent from both top-four lists (0/2 complete pairs). In the full
OCR replay, CNN guide page 8 ranked first and slide 8 third. Transformer guide
page 7 ranked first and slide 7 second. Both required pairs entered the
retrieval budget (4/4 page roles).

The first live answers cited one required page apiece (2/4 roles, 0/2 complete
pairs). Their best region overlaps for the two cited roles were 0.720 on the
CNN diagram and 0.733 on the Transformer guide. All five claims referenced
valid source hashes and pages. The CNN answer explained the top, middle and
bottom orange units correctly; it also mentioned a separate pooling example
on page 25. The Transformer answer correctly identified “cat” as the referent
of “its,” but only cited the guide for that relationship.
[Answers](qa-initial-answers.json) · [Citation grades and search replay](qa-initial-scores.json)

A second run on the same two prompts after changing the general instruction
to cite the visual relationship and its complementary guide explanation
covered 4/4 page roles (2/2 complete pairs). All four claim citations matched
the pinned sources. The prose correctly described the 1/3/5 orange units and
the wider “its” to “cat” arrow. Both guide boxes met the location threshold
(CNN 0.543 and Transformer 0.450), and neither diagram box did (CNN 0.274
and Transformer 0.067). The CNN box omitted the bottom row; the Transformer
box omitted the thick diagonal arrow. Source pairing improved on these
development examples while diagram localization remained incomplete.
[Second-run answers](qa-tuned-answers.json) · [Second-run grades](qa-tuned-scores.json)

## Website trial

The broad prompt produced a standalone BMO HTML file with four network topics,
each with a slide and a teaching-guide citation. All eight cited page numbers
resolve in the pinned PDFs. All eight embedded page images and all eight
detail crops matched fresh renders from the stated pages and boxes. The four
topics describe a dense transformation followed by activation, convolutional
filters producing feature maps, recurrent parameter sharing, and the link
from a Transformer encoder to a decoder. [Artifact digest, claims and checks](site-scores.json)

Visual review found support for each topic's mechanism. Seven of the eight
complete claim paragraphs were supported by their own cited page. The RNN
guide on page 5 explains the hidden state and parameter reuse, but an extra
sentence describes an unfolded diagram absent from that page. The RNN slide
on page 4 correctly shows a loop. The MLP slide crop includes the layer diagram
and clips the bias term at the far right of the equation. The CNN and Transformer
slide boxes occupy about 90% and 82% of their respective pages. Matching the
source bytes establishes the figure origin; it does not measure fine localization
or check the claim's meaning automatically. These results cover one live
website and two repeated diagnostic questions on this collection.

## Visually reviewed example

Codex prepared a second edition from the original eight citations and the same
PDF pages. It removed the unsupported RNN sentence and adjusted seven crop
boxes against the source pixels, including the complete MLP equation and the
encoder-to-decoder attention connection. The original automatic trial and its
scores above are preserved. The reviewed edition has four topics, with eight
supported claim paragraphs. Its eight displayed pages and eight optional detail
images independently matched fresh renders. It is a separate edited example
and does not count as an additional model success.
[Edit receipt and artifact hashes](reviewed-edits.json) · [Reviewed figures](reviewed-scores.json)
