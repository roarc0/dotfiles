#!/usr/bin/env bash
set -euo pipefail
repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_commands git python3 || exit 1
cd "$repo_dir"
[ "$(git rev-parse --show-toplevel)" = "$repo_dir" ] || { eerror 'Run from a repository checkout.'; exit 1; }
current=$(git config --get core.hooksPath || true)
if [ -n "$current" ] && [ "$current" != setup/git ] && [ "$current" != "$repo_dir/setup/git" ]; then
    eerror "Existing core.hooksPath preserved: $current"
    exit 1
fi
git config --local core.hooksPath setup/git
eok 'Repository hooks enabled. Undo with: git config --local --unset core.hooksPath'
