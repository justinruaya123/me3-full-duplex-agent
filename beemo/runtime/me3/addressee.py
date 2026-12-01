"""Local discard evidence for cascaded speech. Unknown addressees keep their turn."""

import re
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile


SAMPLE_RATE = 16000
WINDOW = SAMPLE_RATE // 25
# Half of the nominal active-speech RMS for signed PCM16 in RFC 7874 section 4.
# A low capture level is only a cue to examine additional evidence.
QUIET_RMS = 1300
REFLECTION_WINDOW = SAMPLE_RATE // 2
MIN_LAG = SAMPLE_RATE // 50
MAX_LAG = SAMPLE_RATE // 5
MIN_TONE_HZ = 100
MIN_COHERENT_POWER = .15
FAMILY_ADDRESS = re.compile(
    r"^(?:(?:hey|hi|okay|ok)\s+)?(?:mom|mum|mama|mommy|dad|daddy|papa|"
    r"grandma|grandpa|mother|father|sis|bro)(?:\s*[,!:.]|\s+(?:can|could|please)\b)", re.I)
HANDOFF_VERB = r"(?:pass|bring|hand|fetch|grab|pick up|drop off)"
NAMED_ERRAND = re.compile(
    r"^(?:Hey,?\s+)?([A-Z][a-z'-]+),\s+(?:(?:can|could|would) you\s+|please\s+)?"
    rf"{HANDOFF_VERB}\b")
VOCATIVE = re.compile(
    r"^(?:(hey|hi|hello)[, ]+)?([\w'-]+)([.,!:]?)\s+(.+)", re.I)
HOUSEHOLD_ADDRESS = {"roommate", "roomie", "housemate", "neighbor", "neighbour"}
# "Roomy" also modifies nouns. Treat it as a possible address only when the
# recognizer itself was unsure and the speaker proposes a shared activity.
SHARED_STATUS = re.compile(
    r"^roomy\s+[\w'-]+\s+(?:is|was|has|needs|keeps)\s+[^.!?]*\b(?:again|still|already)\b"
    r"[^.!?]*[.!]\s+(?:groceries|shopping|laundry|dishes|cleaning|dinner|lunch|breakfast|"
    r"takeout|repairs|errands)\?\s*$", re.I)
COORDINATED_TOPICS = re.compile(r"^[\w'-]+(?:\s*,\s*[\w'-]+){0,3},?\s+(?:or|and)\s+", re.I)
SECOND_CLAUSE = re.compile(
    r"^(?:you(?:'re|'ve|'ll|'d)?|your)\b|^[\w'-]+\s+\w+ing\s+your\b", re.I)
FOLLOWUP_ERRAND = re.compile(
    rf"^[\w'-]+(?:'s|'re| (?:is|are))\s+[^.!?]+[,.!?]\s+(?:please\s+)?{HANDOFF_VERB}\b",
    re.I)
# Also common English words when unpunctuated (e.g. "Hope you feel better").
AMBIGUOUS_OPENER = {"hope", "may", "will", "mark", "grant", "say", "wish"}
# A dislocated name can also be the subject of a request to the assistant.
ABOUT_NAME = re.compile(
    r"^(?:(?:is|was|are|were|did|does|can|could|will|would|has|have)\s+"
    r"(?:he|she|they|it)\b|(?:who|what|where|when|how)\s+(?:is|was|are|were)\s+"
    r"(?:he|she|they|it|that)\b|(?:how do you|can you|please)\s+"
    r"(?:spell|pronounce|translate|define)\b)", re.I)
DISCOURSE = {"actually", "also", "anyway", "first", "hey", "hi", "now", "ok",
             "okay", "please", "right", "so", "sure", "then", "wait", "well", "yes"}
SELF_ANNOUNCEMENT = re.compile(
    r"^i(?:'m| am) (?:going to|gonna)\b|^i(?:'ll| will) (?:be|go|head|leave)\b", re.I)
REQUEST = re.compile(
    r"\b(?:you|help|need|want|wish|wonder|advice|suggest|recommend|how|why|which|what)\b|\?", re.I)


@lru_cache(maxsize=1)
def given_names():
    # The unmodified NLTK Names Corpus archive includes its authors' redistribution notice.
    with ZipFile(Path(__file__).with_name("nltk-names.zip")) as archive:
        return frozenset(name.casefold()
                         for entry in ("names/female.txt", "names/male.txt")
                         for name in archive.read(entry).decode("utf-8").splitlines())


def names_someone_else(text):
    if FAMILY_ADDRESS.match(text):
        return True
    address = VOCATIVE.match(text)
    if not address:
        return False
    greeting, name, punctuation, clause = address.groups()
    name = name.casefold()
    if name in DISCOURSE or ABOUT_NAME.match(clause) or COORDINATED_TOPICS.match(clause):
        return False
    if not (greeting or punctuation):
        if name in AMBIGUOUS_OPENER or not (SECOND_CLAUSE.match(clause)
                                            or FOLLOWUP_ERRAND.match(clause)):
            return False
    return name in HOUSEHOLD_ADDRESS or name in given_names() or bool(NAMED_ERRAND.match(text))


def calls_assistant(text, wake):
    words = " ".join(re.findall(r"\w+", text.casefold()))
    words = re.sub(r"^(?:hey|hi|okay|ok) ", "", words)
    for name in ("beemo", "bmo", "bee mo", wake):
        name = " ".join(re.findall(r"\w+", name.casefold()))
        if name and (words == name or words.startswith(name + " ")):
            return True
    return False


def has_stable_reflection(samples, loud):
    """Look for one prominent delayed copy across independent speech windows."""
    import numpy as np

    if samples.size < REFLECTION_WINDOW * 3 // 2:
        return False
    windows = np.lib.stride_tricks.sliding_window_view(samples, REFLECTION_WINDOW)[
        ::REFLECTION_WINDOW // 2].astype(np.float32)
    active = windows[np.sqrt(np.mean(windows * windows, axis=1)) > loud * .25]
    if len(active) < 2:
        return False
    # In the real cepstrum a delayed copy creates a peak at its delay.
    # Reject pitch-period peaks, and require both prominence and positive magnitude.
    spectrum = abs(np.fft.rfft(active * np.hanning(REFLECTION_WINDOW), axis=1))
    floor = np.maximum(spectrum.max(axis=1, keepdims=True) * 1e-5, 1e-6)
    cepstrum = np.fft.irfft(np.log(np.maximum(spectrum, floor)), axis=1)
    lags = cepstrum[:, MIN_LAG:MAX_LAG]
    scatter = np.maximum(np.median(abs(lags), axis=1, keepdims=True), 1e-6)
    prominent = (lags > .035) & (lags > 6 * scatter)
    return bool(np.max(prominent.mean(axis=0)) >= .75)


def discard_reason(text, frames, *, wake="", invited=False, opening_word=None):
    import numpy as np

    text = text.strip().replace("’", "'")
    if calls_assistant(text, wake):
        return None
    if names_someone_else(text):
        return "other addressee"
    if invited:
        return None
    if (opening_word and opening_word[0] == "roomy" and 0 <= opening_word[1] < .7
            and SHARED_STATUS.fullmatch(text)):
        return "uncertain household address followed by a shared activity"

    samples = np.frombuffer(b"".join(frames), dtype="<i2")
    count = samples.size // WINDOW
    if count < 4:
        return None
    blocks = samples[:count * WINDOW].reshape(count, WINDOW).astype(np.float32)
    rms = np.sqrt(np.mean(blocks * blocks, axis=1))
    active = rms[rms > 4]
    if not active.size:
        return None
    loud = np.percentile(active, 90)
    if loud >= QUIET_RMS:
        return None
    if SELF_ANNOUNCEMENT.search(text) and not REQUEST.search(text):
        return "quiet self-directed statement"
    if has_stable_reflection(samples, loud):
        return "quiet speech with a persistent delayed reflection"

    # A stable tonal bed between speech bursts corroborates distant program audio.
    # Ignore the endpoint's digital zeros, DC and mains hum. Ordinary soft speech
    # can be broadband or band-limited and passes without this second cue.
    gap_mask = (rms > max(4, loud * .02)) & (rms < loud * .5)
    gaps = blocks[gap_mask]
    if len(gaps) < 6:
        return None
    power = abs(np.fft.rfft(gaps * np.hanning(WINDOW), axis=1)) ** 2
    power[:, :MIN_TONE_HZ * WINDOW // SAMPLE_RATE] = 0
    norm = power / np.maximum(power.sum(axis=1, keepdims=True), 1)
    bands = norm[:, :-2] + norm[:, 1:-1] + norm[:, 2:]
    if np.median(bands, axis=0).max() <= .5:
        return None
    # Preserve gap positions. A continuous tone retains phase across separate
    # syllables; unrelated voiced sounds can share pitch but restart their phase.
    observed = np.zeros_like(blocks)
    observed[gap_mask] = (gaps - gaps.mean(axis=1, keepdims=True)) / rms[gap_mask, None]
    nfft = 1 << (2 * observed.size - 1).bit_length()
    spectrum = abs(np.fft.rfft(observed.ravel(), n=nfft)) ** 2
    peak = spectrum[MIN_TONE_HZ * nfft // SAMPLE_RATE:].max()
    if 2 * peak > MIN_COHERENT_POWER * gaps.size * np.sum(observed * observed):
        return "quiet speech over persistent tonal audio"
    return None
