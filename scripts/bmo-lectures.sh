#!/usr/bin/env bash
# Use the installed BMO voicechat launcher with a single operator-selected lecture collection.
set -eu
if [[ $# -lt 1 || ! -d "$1" ]]; then
    echo "Usage: scripts/bmo-lectures.sh EXTRACTED_FOLDER [BMO or Pi arguments]" >&2
    exit 2
fi
project=$(cd "$(dirname "$0")/.." && pwd -P)
export ME3_LECTURE_SOURCE=$(cd "$1" && pwd -P)
shift
bmo_root=${ME3_BMO_ROOT:-$project}
if [[ -z "${ME3_BMO_ROOT:-}" && ! -f "$bmo_root/integrations/voicechat/start.sh" ]]; then
    while IFS= read -r line; do
        case "$line" in
            worktree\ *) candidate=${line#worktree } ;;
            "branch refs/heads/hermes/bmo-combined-source") bmo_root=$candidate; break ;;
        esac
    done < <(git -C "$project" worktree list --porcelain)
fi
if [[ ! -f "$bmo_root/integrations/voicechat/start.sh" ]]; then
    echo 'Set ME3_BMO_ROOT to an installed BMO checkout containing integrations/voicechat/start.sh.' >&2
    exit 2
fi
if [[ "$(uname -s)" == Linux ]]; then client_python="$project/.venv-pi/bin/python"; else client_python="$project/.venv313/bin/python"; fi
export ME3_LECTURE_PYTHON=${ME3_LECTURE_PYTHON:-$client_python}
export ME3_LECTURE_CACHE=${ME3_LECTURE_CACHE:-$project/.local/file-index}
# Fail before Pi or any provider is started if the selected source is not indexed.
(cd "$project" && "$ME3_LECTURE_PYTHON" -m me3.files --cache "$ME3_LECTURE_CACHE" status "$ME3_LECTURE_SOURCE" >/dev/null)
export ME3_LECTURE_EXTENSION="$project/integrations/bmo_lectures.mjs"
exec bash "$bmo_root/integrations/voicechat/start.sh" "$@"
