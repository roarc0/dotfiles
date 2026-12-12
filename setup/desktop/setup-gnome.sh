#!/usr/bin/env sh

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_os Linux || exit 1
require_commands gsettings curl unzip fc-cache || exit 1

#xdg-mime default org.gnome.Nautilus.desktop inode/directory

gsettings set org.gnome.settings-daemon.plugins.media-keys screensaver '[<Shift><Alt>x]'
gsettings set org.gnome.settings-daemon.plugins.media-keys max-screencast-length 3600
gsettings set org.gnome.shell.extensions.dash-to-dock click-action 'minimize'
gsettings set org.gnome.desktop.interface show-battery-percentage true
gsettings set org.gnome.desktop.session idle-delay 900
gsettings set org.gnome.gnome-screenshot last-save-directory 'file:///home/roarc/pictures/screenshots'
gsettings set org.gnome.nautilus.preferences click-policy 'single'
gsettings set org.gnome.nautilus.preferences always-use-location-entry true
gsettings set org.gnome.nautilus.preferences show-create-link true
gsettings set org.gnome.nautilus.compression default-compression-format 'tar.xz'
script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
"$script_dir/install-nerd-font-linux.sh" FiraCode
gsettings set org.gnome.desktop.interface monospace-font-name 'Fira Code weight=450 13'
