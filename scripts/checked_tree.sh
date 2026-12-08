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

# Print, NUL-separated, every tracked path: those in the real index and those
# in HEAD. Fails if either list cannot be read in full: a damaged index, or a
# HEAD that does not resolve. That includes a branch with no commit yet, which
# git cannot tell apart from a broken ref here; such a tree is never recorded.
tracked_paths() {
    local top=$1
    git -C "$top" ls-files -z || return 1
    git -C "$top" ls-tree -r -z --name-only HEAD 2>/dev/null || return 1
}

snapshot() {
    local dir index top tree path
    top=$(git rev-parse --show-toplevel) || return 1
    # A fresh index, not a copy of the real one: assume-unchanged or
    # skip-worktree entries in a copy would keep content the tests do not see.
    # Tracked paths go in first, read from disk whatever the ignore rules say (a
    # tracked file can match them) and removed where missing; `add -A` then adds
    # untracked files that are not ignored.
    dir=$(mktemp -d) || return 1
    index="$dir/index"
    if tracked_paths "$top" >"$dir/paths" &&
        # A tracked file now replaced by a directory: the directory's files come
        # in with `add -A`; update-index would refuse the path.
        while IFS= read -r -d '' path; do
            [ -d "$top/$path" ] && [ ! -L "$top/$path" ] || printf '%s\0' "$path"
        done <"$dir/paths" >"$dir/files" &&
        GIT_INDEX_FILE="$index" git -C "$top" update-index --add --remove -z --stdin \
            <"$dir/files" >/dev/null 2>&1 &&
        GIT_INDEX_FILE="$index" git -C "$top" add -A >/dev/null 2>&1 &&
        tree=$(GIT_INDEX_FILE="$index" git -C "$top" write-tree 2>/dev/null); then
        rm -rf "$dir"
        printf '%s\n' "$tree"
        return 0
    fi
    rm -rf "$dir"
    return 1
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
    append "$file" "$tree $(date +%s)" ||
        echo "checked_tree: could not write $file; this run is not recorded" >&2
    return 0
}

# Add a line, keeping the last 50. Under flock where there is one, so two
# checks finishing together do not drop each other's line; without it the
# worst case is a lost line, which costs one extra test run.
append() {
    local file=$1 line=$2 tmp
    (
        command -v flock >/dev/null 2>&1 && flock 9
        tmp=$(mktemp "$file.XXXXXX") || exit 1
        { cat "$file" 2>/dev/null; printf '%s\n' "$line"; } | tail -n 50 >"$tmp" &&
            mv "$tmp" "$file" || { rm -f "$tmp"; exit 1; }
    ) 9>>"$file.lock"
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
