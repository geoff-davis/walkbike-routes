#!/usr/bin/env bash
# Show that tests fail on a base commit and pass on the working tree, as a
# review handoff asks for each fix's regression test (AGENTS.md, "When
# implementing"):
#
#   scripts/fails_on_base.sh <base> <test id>...
#
# The named tests run twice:
#   1. As they are, on the working tree's code.
#   2. On the base's code, in a temporary worktree. That worktree gets the
#      working tree's tests/ in place of the base's.
# The base run reuses this checkout's environment and puts the worktree's src/
# first on the import path. Nothing in the working tree is stashed, swapped or
# changed. Exit status is 0 only when every named test passes on the working
# tree and, on the base, at least one runs and fails.
set -u

if [ "$#" -lt 2 ]; then
    echo "usage: scripts/fails_on_base.sh <base> <test id>..." >&2
    exit 2
fi
base=$1
shift
root=$(git rev-parse --show-toplevel) || exit 2
if ! base_sha=$(git -C "$root" rev-parse --verify --quiet "${base}^{commit}"); then
    echo "fails-on-base: cannot resolve ${base}" >&2
    exit 2
fi

tmp=$(mktemp -d)
cleanup() {
    git -C "$root" worktree remove --force "$tmp/base" >/dev/null 2>&1
    rm -rf "$tmp"
}
trap cleanup EXIT
if ! git -C "$root" worktree add --quiet --detach "$tmp/base" "$base_sha"; then
    echo "fails-on-base: could not check out ${base} in a temporary worktree" >&2
    exit 2
fi
rm -rf "$tmp/base/tests"
cp -a "$root/tests" "$tmp/base/tests"

echo "== working tree ($(git -C "$root" rev-parse --short HEAD), with any uncommitted changes)"
(cd "$root" && uv run --locked pytest -q -p no:cacheprovider "$@")
head_status=$?

echo
echo "== base ${base} ($(git -C "$root" rev-parse --short "$base_sha")), with the working tree's tests"
(
    cd "$tmp/base" || exit 2
    export PYTHONPATH="$tmp/base/src${PYTHONPATH:+:$PYTHONPATH}"
    # Refuse to report a base run that imported the working tree's package.
    where=$(uv run --project "$root" --locked --no-sync python -c \
        'import walkbike_routes, os; print(os.path.realpath(walkbike_routes.__file__))')
    case "$where" in
        "$(realpath "$tmp/base/src")"/*) ;;
        *)
            echo "fails-on-base: the base run imported ${where}, not the base's code" >&2
            exit 97
            ;;
    esac
    uv run --project "$root" --locked --no-sync pytest -q -p no:cacheprovider "$@"
)
base_status=$?

echo
# pytest exits 1 when tests ran and some failed; anything else (an import of
# the wrong code, a collection or usage error, no tests) proves nothing.
if [ "$base_status" -ne 0 ] && [ "$base_status" -ne 1 ]; then
    echo "fails-on-base: inconclusive; the base run ended with status ${base_status}, not a test failure"
    exit 1
fi
if [ "$head_status" -eq 0 ] && [ "$base_status" -eq 1 ]; then
    echo "fails-on-base: passes on the working tree, fails on ${base}"
    exit 0
fi
[ "$head_status" -ne 0 ] && echo "fails-on-base: the working tree run failed (status ${head_status})"
[ "$base_status" -eq 0 ] && echo "fails-on-base: the tests also pass on ${base}"
exit 1
