#!/usr/bin/env sh

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_commands curl zsh || exit 1

curl -fsSL https://raw.githubusercontent.com/zimfw/install/master/install.zsh | zsh
