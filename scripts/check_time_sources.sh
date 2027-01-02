#!/usr/bin/env bash
# scripts/check_time_sources.sh FOLDER [ALLOWED]...
#
# Finds the Nitpick sources below FOLDER that read a clock or sleep: a program that does so can't be tested with a clock of the test's own. ALLOWED are paths below FOLDER, files or folders, that may. Other repositories can use it on theirs.
set -euo pipefail
[[ $# -ge 1 && -d "$1" ]] || { echo "usage: scripts/check_time_sources.sh FOLDER [ALLOWED]..." >&2; exit 2; }
folder="${1%/}"; shift
# The language's own, and the same by the kernel's numbers: nanosleep, gettimeofday, time, clock_gettime, clock_nanosleep, timerfd_create, timerfd_settime
words='\b(mono_now|suspend_until|timerfd\w*|clock_gettime|clock_nanosleep|nanosleep)\b|\bsys\((35|96|201|228|230|283|286)i64\b'
files=0 found=0
while IFS= read -r -d '' file; do
    files=$((files + 1))
    for may in "$@"; do
        may="${may%/}"
        [[ "$file" == "$folder/$may" || "$file" == "$folder/$may"/* ]] && continue 2
    done
    # Comments may speak of clocks
    if lines="$(sed 's#//.*##' "$file" | grep -nE "$words")"; then
        found=1
        sed "s#^#$file:#" <<< "$lines" >&2
    fi
done < <(find "$folder" -name '*.npk' -print0 | sort -z)
(( files > 0 )) || { echo "[time] FAIL: there is no Nitpick source below $folder" >&2; exit 1; }
(( ! found )) || { echo "[time] FAIL: these read a clock or sleep" >&2; exit 1; }
echo "[time] none of $files files reads a clock${*:+, but for $*}"
