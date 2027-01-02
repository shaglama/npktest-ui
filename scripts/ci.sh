#!/usr/bin/env bash
# scripts/ci.sh [--part K/N]
#
# Every gate of npktest-ui: the Phase-0 seed, the proof gate, and the suites. What a suite checks is written at its top. --part 2/3 runs every third step, beginning with the second: several machines share the work.
#
# The other libraries have to be checked out next to this repository. NIKOS is needed too: where it is not installed, as on hosted runners, NPKTEST_UI_ALLOW_NO_NIKOS=1 leaves the proofs out and says so; everything else runs.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

part=1 parts=1
if (( $# > 0 )); then
    [[ $# == 2 && "$1" == --part && "$2" =~ ^([1-9])/([1-9])$ ]] && (( BASH_REMATCH[1] <= BASH_REMATCH[2] )) || {
        echo "usage: scripts/ci.sh [--part K/N]" >&2
        exit 2
    }
    part="${BASH_REMATCH[1]}" parts="${BASH_REMATCH[2]}"
fi

for sibling in alternative-intelligence-cp/nitpick shaglama/npk{compress,img,text-bidi,text-shape,svg,vulkan,render-fb,render-gpu,shader,render-scene,bus,audio,gui}; do
    [[ -d "../${sibling#*/}" ]] || {
        echo "[ci] FAIL: ../${sibling#*/} is missing: git clone https://github.com/$sibling next to this repository" >&2
        exit 1
    }
done

has_nikos=0
if command -v "${IKOS_PP:-ikos-pp}" >/dev/null 2>&1 && command -v "${IKOS_ANALYZER:-ikos-analyzer}" >/dev/null 2>&1; then
    has_nikos=1
elif [[ "${NPKTEST_UI_ALLOW_NO_NIKOS:-0}" != "1" ]]; then
    echo "[ci] FAIL: ikos-pp / ikos-analyzer not found (set NPKTEST_UI_ALLOW_NO_NIKOS=1 to do without the proofs)" >&2
    exit 1
fi

count=0 ran=0
step() { # label, command...
    count=$((count + 1))
    (( (count - 1) % parts == part - 1 )) || return 0
    echo "=== [$count] $1 ==="
    shift
    "$@"
    ran=$((ran + 1))
}

step "the suite of this repository, which tests itself with the gallery of npkgui (AT-TUI-02..08, 12, 14..20, 22, 23)" python3 -B tests/tui02_house.py
step "WP-TUI-14, 23..25 the runner, golden pictures and the program npktest-ui (AT-TUI-12, 19, 22, 25)" python3 -B tests/tui25_runner.py
step "WP-TUI-10..13 comparing pictures next to pixelmatch and a model (AT-TUI-09..12)" python3 -B tests/tui13_pictures.py
step "WP-TUI-05, 13 pictures that are right and wrong (AT-TUI-11)" python3 -B tests/tui11_corpus.py
step "WP-TUI-26 proofs, and no floating point (AT-TUI-01, 21)" python3 -B tests/tui21_proofs.py
step "WP-TUI-15..17 contrast, targets and rings next to floating point (AT-TUI-13..15)" python3 -B tests/tui16_rules.py
step "WP-TUI-23, 24 files that nobody can trust (AT-TUI-19, 20, 24)" python3 -B tests/tui24_files.py
if (( has_nikos )); then
    step "Phase-0 seed (AT-TUI-01, 21)" bash scripts/verify_seed.sh --require-nikos
    step "the proof gate finds planted faults" python3 -B tests/nikos_gate.py
else
    step "Phase-0 seed, without NIKOS (AT-TUI-01)" bash scripts/verify_seed.sh
fi
step "only the runner reads a clock (AT-TUI-23)" scripts/check_time_sources.sh src runner
step "the programs of the README" python3 -B tests/tui28_readme.py
step "the blueprint and the code agree (AT-TUI-01)" python3 -B tests/check_npktest_ui_plan.py

echo "[ci] $ran of $count steps passed (part $part/$parts)$( (( has_nikos )) || echo ', without the proofs')"
