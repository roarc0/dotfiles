# Setup entrypoints

Run these individually for the settings you want to apply. The root `install.sh`
links user configuration and calls `desktop/setup-oh-my-zsh.sh`; it does not run every
script in this directory.

`tools/` contains software installers, `desktop/` contains desktop and shell setup,
`system/` contains host configuration, and `systemd/` holds service templates and
their installers. Old paths in `bin/` and the setup root remain compatibility
symlinks. Use the canonical paths below for new callers.

| Area | Entrypoint |
| --- | --- |
| Development tools | `tools/install-*.sh` (Go, Rust tools, Bun, AWS CLI, Kubernetes tools, etc.) |
| DNS and service HTTPS | `system/check-network.sh` (`--check` or `--fix`) |
| Media disk permissions and export repair | `system/setup-media-disk.sh` and `system/49-media-disk.rules` (root required) |
| DuckDNS user service and timer | `system/setup-duckdns.sh` (installs without enabling) |
| Shell setup | `desktop/setup-oh-my-zsh.sh`, `desktop/setup-zim.sh`, `desktop/setup-tmux.sh` |
| npm tools | `tools/setup-npm.sh` (uses the shell environment's `install_link`) |
| Boot and temporary filesystem settings | `system/setup-grub.sh`, `system/setup-tmpfs.sh` (root required) |
| Desktop configuration | `desktop/setup-sway.sh`, `desktop/setup-gnome.sh`, `desktop/setup-gnome-text.sh`, `desktop/setup-folder-icons.py` |
| Fonts and desktop software | `desktop/install-*.sh` (fonts, Alacritty desktop files, Flatpaks, Zed) |
| Debian Wireshark capture permissions | `system/setup-wireshark-debian.sh` |
| System service templates/installers | `systemd/` |

Tests live in `../tests/`. Shared functions live in `../lib/` and shell aliases in
`../dotfiles/shell/`; normal command entrypoints remain in `../bin/`.

Names ending in `-linux.sh`, `-debian.sh`, or `-ubuntu-tools.sh` identify existing
platform assumptions. AWS CLI, Docker plugins, Flux, Helm, Kubernetes tools, RPK,
and Zed still select Linux x86-64 downloads. Relocation does not add platform
support or change package versions. The Go installer already detects Linux/macOS
and x86-64/ARM64. Review each installer before running it.

## DuckDNS

Run `./setup/system/setup-duckdns.sh` from the repo root, then fill in
`~/.config/duckdns/duckdns.env` with your subdomain and account token. The file is
created with mode `0600`; keep it outside version control. The updater is
`bin/duckdns`, using environment variables rather than command-line credentials.
It verifies HTTPS certificates and treats a DuckDNS `KO` response as a failure.

Enable updates explicitly with `systemctl --user enable --now duckdns.timer`.
The timer updates every 30 minutes. Use `journalctl --user -u duckdns.service`
to inspect results, or `systemctl --user disable --now duckdns.timer` to stop
scheduled updates. User lingering is needed for updates outside login sessions.
The native user service replaces the old system updater and container variants.

## Review notes

- `desktop/setup-gnome-text.sh` adjusts text scaling and replaces the GTK4 CSS file;
  `desktop/setup-gnome.sh` applies broader desktop preferences and installs a font.
  They remain separate because combining them would change what each command does.
- `systemd/` contains legacy templates, not automatically enabled services.
  The broken `nethealth` setup was retired; this does not remove any previously
  installed host units. Use `system/check-network.sh` and `syscheck --category systemd`
  for diagnostics. The network restart timer
  deliberately restarts NetworkManager on a failed connectivity check.
- Storage and container workflows remain under `../scripts/`.
