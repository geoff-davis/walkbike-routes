#!/usr/bin/env bash
# Pre-push test hook: skip the tests when `make check` already passed on the
# tree being pushed, allowing only review records to differ (#141); otherwise
# run them.
#
# prek names only the first pushed ref (PRE_COMMIT_TO_REF) and keeps the rest of
# git's input to itself, so a skip also needs proof that the push covers one
# ref: the `git push` command line above this hook names at most one refspec
# and no option that adds refs. Where that cannot be shown (no /proc, another
# caller, an unknown option), the tests run.
set -u

here=$(cd "$(dirname "$0")" && pwd)

run_tests() {
    exec uv run --locked pytest -q -n 8 --dist worksteal
}

# Print the NUL-separated argv of the nearest `git ... push` ancestor.
push_command_line() {
    local pid=$$ parent args depth
    for depth in 1 2 3 4 5 6 7 8; do
        parent=$(awk '/^PPid:/ {print $2}' "/proc/$pid/status" 2>/dev/null) || return 1
        [ -n "$parent" ] && [ "$parent" -gt 1 ] || return 1
        pid=$parent
        mapfile -d '' args <"/proc/$pid/cmdline" 2>/dev/null || return 1
        [ "${#args[@]}" -gt 0 ] || continue
        case "${args[0]##*/}" in
            git | git.exe) ;;
            *) continue ;;
        esac
        printf '%s\0' "${args[@]}"
        return 0
    done
    return 1
}

# Succeed only for `git [global options] push [allowed options] [remote [refspec]]`
# that can push one ref at most.
single_ref_push() {
    local -a argv positional=()
    local i=1 arg
    mapfile -d '' argv < <(push_command_line) || return 1
    [ "${#argv[@]}" -gt 0 ] || return 1
    # git's own options, up to the subcommand.
    while [ "$i" -lt "${#argv[@]}" ]; do
        arg=${argv[$i]}
        case "$arg" in
            push) break ;;
            -C | -c | --git-dir | --work-tree | --namespace) i=$((i + 2)); continue ;;
            -*) i=$((i + 1)); continue ;;
            *) return 1 ;;
        esac
    done
    [ "${argv[$i]:-}" = push ] || return 1
    i=$((i + 1))
    while [ "$i" -lt "${#argv[@]}" ]; do
        arg=${argv[$i]}
        i=$((i + 1))
        case "$arg" in
            -u | --set-upstream | -q | --quiet | -v | --verbose | -f | --force | \
                --force-with-lease | --force-with-lease=* | --force-if-includes | \
                --progress | --no-progress | --porcelain | -n | --dry-run) ;;
            --) positional+=("${argv[@]:$i}"); break ;;
            -*) return 1 ;;
            *) positional+=("$arg") ;;
        esac
    done
    case "${#positional[@]}" in
        0 | 1)
            # Refs come from config: only the default one-branch modes.
            case "$(git config --get push.default || echo simple)" in
                simple | current | upstream | tracking) ;;
                *) return 1 ;;
            esac
            ! git config --get-regexp '^remote\..*\.push$' >/dev/null 2>&1 || return 1
            ;;
        2)
            case "${positional[1]}" in
                *'*'* | : | +:) return 1 ;;
            esac
            ;;
        *) return 1 ;;
    esac
    [ "$(git config --type=bool --get push.followTags || echo false)" = false ] || return 1
    ! git config --type=bool --get-regexp '^remote\..*\.mirror$' 2>/dev/null | grep -q ' true$' || return 1
    return 0
}

ref=${PRE_COMMIT_TO_REF:-HEAD}
tree=$("$here/checked_tree.sh" verified "$ref") || run_tests
single_ref_push || {
    echo "pytest: make check passed on this tree, but the push may cover other refs; running the tests"
    run_tests
}
echo "pytest: skipped, make check passed on tree ${tree:0:12} (only review records differ)"
exit 0
