# Setup entrypoints

Run these individually for the settings you want to apply. The root `install.sh`
links user configuration and calls `desktop/setup-oh-my-zsh.sh`; it does not run every
script in this directory.

`tools/` contains software installers, `desktop/` contains desktop and shell setup,
`system/` contains host configuration, `storage/` contains Btrfs/ZFS workflows,
and `git/` contains repository hooks and their installer.
Use the canonical paths below; old aliases have been removed.

| Area | Entrypoint |
| --- | --- |
| Development tools | `tools/install-*.sh` (Go, Rust tools, Bun, AWS CLI, Kubernetes tools, etc.) |
| DNS and service HTTPS | `system/check-network.sh` (`--check` or `--fix`) |
| Media disk permissions and export repair | `system/setup-media-disk.sh` and `system/49-media-disk.rules` (root required) |
| DuckDNS user service and timer | `system/setup-duckdns.sh` (installs without enabling) |
| Shell setup | `desktop/setup-oh-my-zsh.sh`, `desktop/setup-zim.sh`, `desktop/setup-tmux.sh` |
| npm tools | `tools/setup-npm.sh` (loads the shared install helpers) |
| Boot and temporary filesystem settings | `system/setup-grub.sh`, `system/setup-tmpfs.sh` (root required) |
| macOS preferences | [`../os/macosx/setup/setup-macos-defaults.sh`](../os/macosx/setup/setup-macos-defaults.sh) (explicit opt-in) |
| Desktop configuration | `desktop/setup-sway.sh`, `desktop/setup-gnome.sh`, `desktop/setup-gnome-text.sh`, `desktop/setup-folder-icons.py` |
| Fonts and desktop software | `desktop/install-*.sh` (fonts, Alacritty desktop files, Flatpaks, Zed) |
| Debian Wireshark capture permissions | `system/setup-wireshark-debian.sh` |
| Storage setup and maintenance | `storage/btrfs/`, `storage/zfs/` |

Tests live in `../tests/`. Shared functions live in `../lib/` and shell aliases in
`../dotfiles/shell/`; normal command entrypoints live in `../os/<profile>/bin/`.

Names ending in `-linux.sh`, `-debian.sh`, or `-ubuntu-tools.sh` identify existing
platform assumptions. AWS CLI, Docker plugins, Flux, Helm, Kubernetes tools, RPK,
and Zed still select Linux x86-64 downloads. Guards reject unsupported operating systems, architectures, and missing tools
before downloads or changes. They do not add platform support or change package versions. The Go installer already detects Linux/macOS
and x86-64/ARM64. Review each installer before running it.

## DuckDNS

Run `./setup/system/setup-duckdns.sh` from the repo root, then fill in
`~/.config/duckdns/duckdns.env` with your subdomain and account token. The file is
created with mode `0600`; keep it outside version control. The updater is
`os/unixlike/bin/duckdns`, using environment variables rather than command-line credentials.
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
- Legacy systemd watchdog/startup templates and Distrobox/Toolbox scripts were
  removed. No host units or containers were stopped or uninstalled by this cleanup.
  Use `system/check-network.sh` and `syscheck --category systemd` for diagnostics.

## Repository Git hook

Run `./setup/git/setup-hooks.sh` once per checkout. It sets only this repo’s
`core.hooksPath` to `setup/git`, preserving any different configured hook directory.
Undo with `git config --local --unset core.hooksPath`; the old `.git/hooks` files
are left intact. The pre-commit hook rejects newly introduced literal user home
paths in shared scripts/configuration, examines staged content, and allows
unchanged paths in renamed files. Explicit host snapshots under `dotfiles/agents/`
and `dotfiles/snapshots/` are excluded. This path check is not a secret scanner;
always review credentials before committing.

macOS-specific setup lives in `../os/macosx/setup/`: system defaults, the Homebrew
`brewfile`, and setup notes (`tips`). `brew-sync` remains a command in the macOS
profile’s `bin/`; its default inventory is `os/macosx/setup/brewfile`. Shared
installers stay here so Linux and macOS use one implementation.
