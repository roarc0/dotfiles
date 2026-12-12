#!/usr/bin/env sh

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_os Linux || exit 1
require_commands flatpak || exit 1

flatpak install flathub org.telegram.desktop
flatpak install flathub org.mozilla.firefox
