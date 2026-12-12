#!/usr/bin/env sh

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_os Linux || exit 1
require_commands curl unzip fc-cache || exit 1

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
"$script_dir/install-nerd-font.sh" JetBrainsMono
"$script_dir/install-nerd-font.sh" NerdFontsSymbolsOnly
"$script_dir/install-nerd-font.sh" FiraCode
"$script_dir/install-nerd-font.sh" Hack
