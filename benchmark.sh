#!/usr/bin/env bash
# Run the current BMO worktree. Use --legacy for the archived Whisper/Kokoro profile.
set -euo pipefail
cd "$(dirname "$0")"
if [[ ${1-} == --legacy ]]; then
    shift
    exec ./scripts/legacy-benchmark.sh "$@"
fi
root=${ME3_BMO_ROOT:-}
if [[ -z "$root" ]]; then
    root=$(git worktree list --porcelain | awk '
        /^worktree / { path=substr($0, 10) }
        $0 == "branch refs/heads/hermes/voicechat-trial" { print path }
    ')
fi
if [[ -z "$root" || ! -f "$root/me3/bmo.py" || ! -x "$root/benchmark.sh" ]]; then
    echo 'Set ME3_BMO_ROOT to the BMO checkout containing its benchmark.sh.' >&2
    exit 2
fi
exec "$root/benchmark.sh" "$@"
