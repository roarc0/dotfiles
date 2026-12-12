#!/usr/bin/env bash
set -euo pipefail

repo_dir=$(cd -- "$(dirname -- "$(readlink -f "${BASH_SOURCE[0]}")")/../.." && pwd)
unit_dir="$HOME/.config/systemd/user"
config_dir="$HOME/.config/duckdns"
umask 077
mkdir -p "$unit_dir" "$config_dir"
if [[ ! -e "$config_dir/duckdns.env" ]]; then
    cp "$repo_dir/setup/system/duckdns.env.example" "$config_dir/duckdns.env"
fi
for unit in duckdns.service duckdns.timer; do
    destination="$unit_dir/$unit"
    if [[ -e "$destination" || -L "$destination" ]]; then
        [[ "$destination" -ef "$repo_dir/dotfiles/systemd/user/$unit" ]] && continue
        cp -a --backup=numbered -- "$destination" "$destination.before-env"
    fi
    ln -sfn "$repo_dir/dotfiles/systemd/user/$unit" "$destination"
done
systemctl --user daemon-reload
printf 'Configure %s/duckdns.env, then enable with:\n' "$config_dir"
echo '  systemctl --user enable --now duckdns.timer'
