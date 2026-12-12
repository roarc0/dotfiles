#!/usr/bin/env sh

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_commands git || exit 1

git clone https://github.com/tmux-plugins/tpm ~/.tmux/plugins/tpm

echo "open tmux and type C-s + I"
