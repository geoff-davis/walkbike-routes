#!/usr/bin/env bash
# Remember which trees passed `make check`, so the pre-push hook need not run
# the tests again on the same files (#141).
#
#   checked_tree.sh snapshot      print the tree of the files on disk now
#   checked_tree.sh record TREE   record TREE as checked, if the files on disk
#                                 still match it and the run was a full one
#   checked_tree.sh verified REF  exit 0 if REF's tree was checked, allowing
#                                 differences only in review records
#
# The snapshot is the working tree, tracked files plus untracked files that are
# not ignored, not HEAD: a test run sees what is on disk, and a commit made
# from a dirty tree must not count as checked. Records live in the repository's
# shared git directory, so every worktree sees them, and nothing is committed.
# Any error means "not verified", so the hook runs the tests.
set -u

records() {
    local common
    common=$(git rev-parse --path-format=absolute --git-common-dir) || return 1
    printf '%s/walkbike-checked-trees\n' "$common"
}

snapshot() {
    local tmp index top status=0
    top=$(git rev-parse --show-toplevel) || return 1
    tmp=$(mktemp) || return 1
    index=$(git rev-parse --path-format=absolute --git-path index) || index=
    # Start from the real index so unchanged files are not hashed again.
    if [ -n "$index" ] && [ -f "$index" ]; then
        cp "$index" "$tmp" || status=1
    else
        rm -f "$tmp"
    fi
    if [ "$status" -eq 0 ]; then
        GIT_INDEX_FILE="$tmp" git -C "$top" add -A >/dev/null 2>&1 &&
            GIT_INDEX_FILE="$tmp" git -C "$top" write-tree || status=1
    fi
    rm -f "$tmp"
    return "$status"
}

record() {
    local tree=${1:-} now file
    if [ -z "$tree" ]; then
        echo "checked_tree: record needs a tree" >&2
        return 2
    fi
    if [ -n "${PYTEST_ARGS:-}" ] || [ -n "${PYTEST_ADDOPTS:-}" ]; then
        echo "checked_tree: extra pytest arguments set; not recording this run as checked" >&2
        return 0
    fi
    if ! now=$(snapshot) || [ "$now" != "$tree" ]; then
        echo "checked_tree: files changed during the run; not recording it as checked" >&2
        return 0
    fi
    file=$(records) || return 0
    { cat "$file" 2>/dev/null; printf '%s %s\n' "$tree" "$(date +%s)"; } |
        tail -n 50 >"$file.tmp" && mv "$file.tmp" "$file"
    return 0
}

# Paths that may differ between the checked tree and the pushed one: the
# review records written after the run, which no test reads.
only_review_records() {
    local path
    while IFS= read -r path; do
        case "$path" in
            '') ;;
            plans/*/*) return 1 ;;
            plans/*_review.md) ;;
            *) return 1 ;;
        esac
    done
    return 0
}

verified() {
    local ref=${1:-} target file tree _ changed
    [ -n "$ref" ] || return 1
    target=$(git rev-parse --verify --quiet "$ref^{tree}") || return 1
    file=$(records) || return 1
    [ -f "$file" ] || return 1
    while read -r tree _; do
        [ -n "$tree" ] || continue
        changed=$(git diff --no-renames --name-only "$tree" "$target" 2>/dev/null) || continue
        if printf '%s\n' "$changed" | only_review_records; then
            printf '%s\n' "$tree"
            return 0
        fi
    done <"$file"
    return 1
}

case "${1:-}" in
    snapshot) snapshot ;;
    record) record "${2:-}" ;;
    verified) verified "${2:-}" ;;
    *)
        echo "usage: checked_tree.sh snapshot | record TREE | verified REF" >&2
        exit 2
        ;;
esac
