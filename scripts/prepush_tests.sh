#!/usr/bin/env bash
# Pre-push test hook: skip the tests when `make check` already passed on the
# tree being pushed, allowing only review records to differ (#141); otherwise
# run them. prek names the pushed commit in PRE_COMMIT_TO_REF; without it the
# hook checks HEAD.
set -u

here=$(cd "$(dirname "$0")" && pwd)
ref=${PRE_COMMIT_TO_REF:-HEAD}

if tree=$("$here/checked_tree.sh" verified "$ref"); then
    echo "pytest: skipped, make check passed on tree ${tree:0:12} (only review records differ)"
    exit 0
fi
exec uv run --locked pytest -q -n 8
