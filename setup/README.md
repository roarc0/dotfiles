# Setup entrypoints

Run these individually for the settings you want to apply. The root `install.sh`
links user configuration and calls `setup-oh-my-zsh.sh`; it does not run every
script in this directory.

| Area | Entrypoint |
| --- | --- |
| DNS and service HTTPS | `check-network.sh` (`--check` or `--fix`) |
| Media disk permissions and export repair | `setup-media-disk.sh` (root required) |
| DuckDNS user service and timer | `setup-duckdns.sh` (installs without enabling) |
| Shell setup | `setup-oh-my-zsh.sh`, `setup-zim.sh` |
| npm tools | `setup-npm.sh` (uses the shell environment's `install_link`) |
| Boot and temporary filesystem settings | `setup-grub.sh`, `setup-tmpfs.sh` (root required) |
| Desktop configuration | `setup-sway.sh`, `setup-gnome-text.sh` |
| Debian Wireshark capture permissions | `setup-wireshark-debian.sh` |
| System service templates/installers | `systemd/` |

Tests live in `../tests/`. Shared functions live in `../lib/` and shell aliases in
`../dotfiles/shell/`; normal command entrypoints remain in `../bin/`.

## DuckDNS

Run `./setup/setup-duckdns.sh` from the repo root, then fill in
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

- `setup-gnome-text.sh` adjusts text scaling and replaces the GTK4 CSS file;
  `../bin/setup-gnome` applies broader desktop preferences and installs a font.
  They remain separate because combining them would change what each command does.
- `systemd/` contains legacy templates, not automatically enabled services.
  The broken `nethealth` setup was retired; this does not remove any previously
  installed host units. Use `check-network.sh` and `syscheck --category systemd`
  for diagnostics. The network restart timer
  deliberately restarts NetworkManager on a failed connectivity check.
- Storage and container workflows remain under `../scripts/`.
