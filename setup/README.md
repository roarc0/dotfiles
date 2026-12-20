# Setup entrypoints

The root `install.sh` links user configuration and offers the relevant shell/OS
setup. Other setup scripts are invoked individually; profiles never run them.
Run the paths below from the repository root.

| Scope | Location |
| --- | --- |
| Shared tools (Go, Bun, fzf, npm, etc.) | `os/unixlike/setup/tools/` |
| Shared shell setup (Oh My Zsh, Zim, tmux) | `os/unixlike/setup/shell/` |
| Linux desktop, fonts, and icons | `os/linux/setup/desktop/` |
| Linux tools (AWS CLI, Docker plugins, Kubernetes, etc.) | `os/linux/setup/tools/` |
| Linux DNS, HTTPS, DuckDNS, media permissions, tmpfs | `os/linux/setup/system/` |
| Linux filesystem creation and mount integration | `os/linux/setup/storage/` |
| Debian-family Cloudflared, Wireshark, GRUB setup | `os/debian/setup/` |
| Gentoo Portage build space on zram | `os/gentoo/setup/system/` |
| Ubuntu package bundle | `os/ubuntu/setup/tools/install-tools.sh` |
| macOS preferences, Homebrew inventory, notes | `os/macosx/setup/` |
| Repository Git hooks | `setup/git/` |

Use the narrowest applicable platform. Shared installers have one implementation
under `unixlike`; do not copy them into each OS. Filenames omit platform suffixes:
`os/linux/setup/tools/install-helm.sh`, `os/macosx/setup/setup-defaults.sh`.
Root `setup/` contains only repository bootstrap and hooks. Shared libraries stay
in `lib/`, and configuration in `dotfiles/`.

Guards check supported operating systems, architectures, and required tools before
changes. Moving a script does not add platform support: several Linux installers
still select x86-64 downloads. Debian-family setup is explicitly invoked on hosts
with the required tools, including Ubuntu; it is not an extra automatic profile.

Routine storage commands live in `os/linux/bin/btrfs-*`,
`os/linux/bin/zfs-backup-home`, and `os/unixlike/bin/zfs-*`. The ZFS home backup
uses Linux's `mountpoint`; the shared ZFS commands require an installed ZFS toolset.
Use an explicit executable path with sudo if its PATH excludes your profile bins.
See the [Btrfs workflow](../os/linux/setup/storage/btrfs/README.md) and
[ZFS workflow](../os/linux/setup/storage/zfs/README.md). Backup exclusions, deletion
flags, import flags, and mount defaults are unchanged by this layout.

## DuckDNS

Run `./os/linux/setup/system/setup-duckdns.sh`, then fill in
`~/.config/duckdns/duckdns.env` with your subdomain and account token. The file is
created with mode `0600`; keep it outside version control. The updater is
`os/unixlike/bin/duckdns`, using environment variables rather than command-line
credentials. It verifies HTTPS certificates and treats `KO` as a failure.

Enable explicitly with `systemctl --user enable --now duckdns.timer`.
The timer updates every 30 minutes. Inspect with
`journalctl --user -u duckdns.service`; stop scheduled updates with
`systemctl --user disable --now duckdns.timer`. User lingering is needed outside
login sessions. Setup installs the units without enabling the timer.

## macOS

`os/macosx/setup/setup-defaults.sh` changes system preferences only when invoked
or accepted in the root installer's prompt. `brew-sync` remains a macOS command;
its default inventory is `os/macosx/setup/brewfile`. Notes live alongside it in
`tips`. Loading the profile does not apply preferences or install packages.

## Repository Git hook

Run `./setup/git/setup-hooks.sh` once per checkout. It sets only this repo's
`core.hooksPath` to `setup/git`, preserving any different configured hook directory.
Undo with `git config --local --unset core.hooksPath`; old `.git/hooks` files stay
intact. The hook rejects new literal user home paths in shared staged code and
configuration, allowing unchanged paths in renamed files. Explicit host snapshots
under `dotfiles/agents/` and `dotfiles/snapshots/` are excluded. This path check is
not a secret scanner; review credentials before committing.
