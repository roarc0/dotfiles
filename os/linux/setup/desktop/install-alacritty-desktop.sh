#!/usr/bin/env sh

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_os Linux || exit 1
require_commands curl update-desktop-database || exit 1

curl -#L https://raw.githubusercontent.com/alacritty/alacritty/master/extra/logo/alacritty-term.svg -o ~/.local/share/icons/Alacritty.svg
curl -#L https://raw.githubusercontent.com/alacritty/alacritty/master/extra/linux/Alacritty.desktop -o ~/.local/share/applications/Alacritty.desktop
update-desktop-database
