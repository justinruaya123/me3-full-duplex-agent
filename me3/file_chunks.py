"""Map embedding windows back to canonical Unicode extraction offsets."""

from pathlib import PurePosixPath

BODY_TOKENS = 224
PREFIX_TOKENS = 24
OVERLAP = 32
SCHEMA = "canonical-utf8-lf-v2/minilm-window-224-24-32-v1"


def title_prefix(path, encoder):
    title = PurePosixPath(path).name
    offsets = encoder.token_offsets(title)
    if len(offsets) > PREFIX_TOKENS:
        title = title[:offsets[PREFIX_TOKENS - 1][1]]
    return title + "\n"


def windows(text, parts, path, encoder):
    """Split at structure where possible, overlapping only forced token cuts."""
    prefix = title_prefix(path, encoder)
    for start, end, first, _, body in parts:
        offset = 0
        while offset < len(body):
            rest = body[offset:]
            offsets = encoder.token_offsets(rest)
            count = min(BODY_TOKENS, len(offsets))
            cut = len(rest) if count == len(offsets) else offsets[count][0]
            while encoder.token_count(prefix + rest[:cut]) > encoder.max_tokens:
                count -= 1
                if count < 1:
                    raise ValueError("Encoder cannot fit a body token with its title")
                cut = offsets[count][0]
            next_offset = cut
            if cut < len(rest):
                boundary = rest.rfind("\n", 0, cut)
                if boundary >= cut // 3:
                    cut = next_offset = boundary + 1
                elif count > OVERLAP:
                    next_offset = offsets[count - OVERLAP][0]
            if cut < 1 or next_offset < 1:
                raise ValueError("Tokenizer did not produce an addressable window")
            chunk = rest[:cut]
            if chunk.strip():
                yield (start + offset, start + offset + cut, first,
                       first + chunk.count("\n") - int(chunk.endswith("\n")), chunk)
            first += rest[:next_offset].count("\n")
            offset += next_offset
