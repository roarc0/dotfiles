#!/usr/bin/env sh

script_dir=$(dirname -- "$(readlink -f "$0")")
"$script_dir/install-nerd-font-linux.sh" JetBrainsMono
"$script_dir/install-nerd-font-linux.sh" NerdFontsSymbolsOnly
"$script_dir/install-nerd-font-linux.sh" FiraCode
"$script_dir/install-nerd-font-linux.sh" Hack
