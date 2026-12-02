// Native output transcripts have no segment-bound PCM completion callback.
export function playbackStatus(event, profile) {
  if (profile !== "cascaded") return "unknown";
  if (event.kind === "playing") return "started";
  if (event.kind === "deferred" || event.kind === "interrupted") return "interrupted";
  if (event.kind !== "played" || !Number.isSafeInteger(event.frames) ||
      !Number.isSafeInteger(event.expected_frames) || event.expected_frames <= 0) return "unknown";
  if (event.frames < event.expected_frames) return "interrupted";
  return event.frames === event.expected_frames && event.signal_frames > 0 ? "completed" : "unknown";
}
