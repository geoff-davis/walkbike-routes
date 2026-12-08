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
# first on the import path; a plugin inside that pytest process makes the run
# inconclusive if it imported walkbike_routes from anywhere else. Nothing in the
# working tree is stashed, swapped or changed. Exit status is 0 only when every
# named test runs and passes on the working tree (none skipped) and, on the
# base, at least one runs and fails.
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

tmp=$(mktemp -d) || { echo "fails-on-base: could not make a temporary directory" >&2; exit 2; }
if [ -z "$tmp" ] || [ ! -d "$tmp" ]; then
    echo "fails-on-base: could not make a temporary directory" >&2
    exit 2
fi
made=""
cleanup() {
    # Only a worktree at $tmp/base, inside the folder this run just made, so it
    # can only be this run's own: git may register it even when the checkout
    # fails (a failing post-checkout hook).
    [ -n "$made" ] && git -C "$root" worktree remove --force "$tmp/base" >/dev/null 2>&1
    rm -rf "$tmp"
}
trap cleanup EXIT
made=1
if ! git -C "$root" worktree add --quiet --detach "$tmp/base" "$base_sha"; then
    echo "fails-on-base: could not check out ${base} in a temporary worktree" >&2
    exit 2
fi
if ! { rm -rf "$tmp/base/tests" && cp -a "$root/tests" "$tmp/base/tests"; }; then
    echo "fails-on-base: could not copy the working tree's tests to the base" >&2
    exit 2
fi

# Inside the base's pytest process: if walkbike_routes was imported, it must
# have come from the base's src/. A test that never imports it (a shell or file
# check) is fine. The path comes in through the environment, not the source.
mkdir -p "$tmp/guard"
cat > "$tmp/guard/fob_guard.py" <<'GUARD'
import os, sys
WANT = os.path.realpath(os.environ["FOB_BASE_SRC"]) + os.sep
def pytest_sessionfinish(session, exitstatus):
    module = sys.modules.get("walkbike_routes")
    if module is None:
        return
    where = os.path.realpath(module.__file__)
    if not where.startswith(WANT):
        sys.stderr.write("fails-on-base: the base run imported walkbike_routes from %s\n" % where)
        session.exitstatus = 97
GUARD

# counts <junit xml>: "tests failures errors skipped" over every suite.
counts() {
    uv run --project "$root" --locked --no-sync python - "$1" <<'COUNT'
import sys, xml.etree.ElementTree as ET
suites = ET.parse(sys.argv[1]).getroot().iter("testsuite")
total = [0, 0, 0, 0]
for s in suites:
    for i, k in enumerate(("tests", "failures", "errors", "skipped")):
        total[i] += int(s.get(k, 0))
print(*total)
COUNT
}

echo "== working tree ($(git -C "$root" rev-parse --short HEAD), with any uncommitted changes)"
(cd "$root" && uv run --locked pytest -q -p no:cacheprovider --junitxml="$tmp/head.xml" "$@")
head_status=$?
read -r h_tests h_fail h_err h_skip < <(counts "$tmp/head.xml" 2>/dev/null || echo "0 0 0 0")

echo
echo "== base ${base} ($(git -C "$root" rev-parse --short "$base_sha")), with the working tree's tests"
(
    cd "$tmp/base" || exit 2
    export PYTHONPATH="$tmp/base/src:$tmp/guard${PYTHONPATH:+:$PYTHONPATH}"
    export FOB_BASE_SRC="$tmp/base/src"
    uv run --project "$root" --locked --no-sync pytest -q -p no:cacheprovider -p fob_guard \
        --junitxml="$tmp/base.xml" "$@"
)
base_status=$?
read -r b_tests b_fail b_err b_skip < <(counts "$tmp/base.xml" 2>/dev/null || echo "0 0 0 0")

echo
if [ "$head_status" -ne 0 ] || [ "$h_tests" -eq 0 ] || [ "$h_skip" -ne 0 ]; then
    echo "fails-on-base: the working tree run did not pass every test (status ${head_status}; ${h_tests} run, ${h_skip} skipped)"
    exit 1
fi
# pytest exits 1 when tests ran and some failed; anything else (the wrong code
# imported, a collection or usage error, no tests) proves nothing.
if [ "$base_status" -eq 0 ]; then
    echo "fails-on-base: the tests also pass on ${base}"
    exit 1
fi
if [ "$base_status" -ne 1 ] || [ $((b_fail + b_err)) -eq 0 ]; then
    echo "fails-on-base: inconclusive; the base run ended with status ${base_status}, not a test failure"
    exit 1
fi
echo "fails-on-base: passes on the working tree, fails on ${base}"
exit 0
