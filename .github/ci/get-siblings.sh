#!/usr/bin/env bash
# .github/ci/get-siblings.sh: checks out Nitpick and the libraries of .github/ci/pins.env next to this repository, each at its commit. Git itself checks that a commit is what its number says.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
# shellcheck source=pins.env
source .github/ci/pins.env
get() { # url commit folder
    git init -q "$3"
    git -C "$3" fetch -q --depth 1 "$1" "$2"
    git -C "$3" checkout -q --detach FETCH_HEAD
    [[ "$(git -C "$3" rev-parse HEAD)" == "$2" ]] || { echo "error: $3 is not at $2" >&2; exit 1; }
    echo "[siblings] ${3##*/} $2"
}
get "$NITPICK_REPO" "$NITPICK_COMMIT" ../nitpick
while read -r name commit; do get "https://github.com/shaglama/$name.git" "$commit" "../$name"; done <<< "$SIBLINGS"
