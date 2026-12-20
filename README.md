# dotfiles

Portable shell environment and tool configuration for Unix systems (Linux & macOS).
Manages dotfiles, shell aliases, functions, and system-specific settings across multiple machines.

## Quick Start

```bash
git clone <repo> ~/env
cd ~/env
./install.sh
```

This will:
- Link shell configs (`~/.zshrc`, `~/.bashrc`, `~/.profile`)
- Install bin scripts to PATH
- Apply OS-specific setup (XDG dirs on Linux, VSCode paths on both)
- Symlink config files from `dotfiles/config/*` to platform-appropriate locations
- Setup Oh My Zsh if available

## Structure

```
dotfiles/         # Home directory configs
  agents/         # Agent configuration snapshots grouped by host
  snapshots/      # Package inventories grouped by host
  config/         # XDG config files symlinked to ~/.config
  local/          # User-local data (icons, fonts, applications)
  systemd/        # Systemd user services
  shell/          # Sourced shell aliases
  profile         # Shell environment (sourced by all shells)
  zshrc           # Zsh config
  bashrc          # Bash config
  gitconfig       # Git config
lib/              # Reusable shell helpers, sourced explicitly by callers
setup/            # Repository bootstrap and Git hooks
  git/            # Tracked hooks and opt-in installer
tests/            # Setup and system-check regression tests
apps/             # App containers, configuration, and lifecycle scripts
os/               # Cumulative shell profiles and everyday commands
  unixlike/       # Shared profile/bin/setup for Linux and macOS
  linux/          # Linux profile/bin/setup (profile always loaded on Linux)
  macosx/         # macOS profile/bin and platform setup
    setup/        # macOS defaults, Homebrew inventory, and setup notes
  debian/         # Debian-family setup
  ubuntu/         # Ubuntu profile/bin/setup
  archlinux/      # Arch-specific overrides
  gentoo/         # Gentoo-specific overrides
patches/          # Targeted overrides (e.g. libinput quirks)
dotfiles/profile  # Environment initialization (sourced by shells)
install.sh        # Setup script
```

## Environment

`dotfiles/profile` is sourced by shells and sets up:
- `$ENV_HOME` — repo root directory
- `$PATH` — includes each loaded profile’s `os/<profile>/bin/`
- Aliases from `dotfiles/shell/` and common/install helpers from `lib/`
- OS/distro profile overlays if available
- `$ENV_OS` / `$ENV_DISTRO` — resolved runtime platform values

OS and distro detection is automatic via `$OSTYPE` (or `uname -s`) and `/etc/os-release`.
Load order:
1. `os/unixlike/profile` on both platforms.
2. `os/macosx/profile` on macOS, or `os/linux/profile` on Linux.
3. `os/<distro>/profile` on Linux when present (`ID=arch` maps to `archlinux`).

Each layer adds its `bin/` to PATH before loading its profile. More specific
commands take precedence: Gentoo loads `unixlike → linux → gentoo`; macOS loads
`unixlike → macosx`. `$ENV_PROFILES` lists the selected layers. Open a new shell
after moving commands so PATH uses the new directories.

Setup entrypoints are listed in [setup/README.md](setup/README.md). Invoke them
individually as needed; the root installer remains `./install.sh`.

## Tracking New Configs

Use `dotfiles-track-config` to add a new config folder to version control:

```bash
dotfiles-track-config ~/.config/nvim
dotfiles-track-config ~/.mytool
```

This will:
1. Move the folder into `dotfiles/config/<name>`
2. Create a symlink from the original location back to the repo
3. Print the git command to commit it

Then run `./install.sh` on other machines to recreate the symlinks.

Track individual non-sensitive configurations only. The tracker refuses known
credential stores (SSH/GPG/cloud/container credentials), external symlinks, and
whole home/config directories. These guards are not a secret scanner: review
the diff before committing. Replacements preserve old files or directories in
unique `<path>.before-env.*/original` backups, ignored by Git. The installer and
doctor use the same backup helper; restore a backup manually after removing the
replacement symlink if needed. Existing `.bak` files are left untouched.

Gentoo update details and recovery commands are in [os/gentoo/README.md](os/gentoo/README.md).

Shared helper usage and command naming are documented in [lib/README.md](lib/README.md).

There are no symlinks or compatibility aliases in the versioned repository.
Moved commands use their canonical paths. The installer still creates links
from your home into the repo; those deployment links are outside the repository.
`agent-backup` stores host-specific configurations in `dotfiles/agents/<host>/`,
and `pkg-snapshot` stores inventories in `dotfiles/snapshots/<host>/`. They are
saved/restored explicitly and are not auto-installed by `install.sh`.

## Validation & Preview

Run the repository checks as your normal user, without sudo:

```bash
python3 tests/run.py
```

Tests use disposable homes/files and mocked privileged/service commands. The
port test starts and stops only its own loopback listeners. Missing optional
dependencies and platform-specific checks are reported as skips. GitHub Actions
runs the same command on Linux and macOS; Portage-dependent tests also need a
local Gentoo run. These checks do not install configuration or restart services
on the host.

Preview changes without applying them:

```bash
./install.sh --dry-run
```

Validate links and dependencies:

```bash
dotfiles-doctor
dotfiles-doctor --fix
```

For bulk app updates/restarts and enable/disable, use
[`apps/apps.sh`](apps/README.md); `./apps/apps.sh status` refreshes the
`apps/apps.status` inventory from installed services.

Install the small service dashboard, publish loopback-only web apps over
Tailscale HTTPS, then check Linux DNS and the published addresses:

```bash
./apps/dashboard/run.sh install
./apps/apps.sh serve
syscheck --category network
syscheck --fix --category network
```

`apps.sh serve` enables persistent Tailscale Serve HTTPS for running apps that
listen only on loopback: the dashboard on port 443, Sonarr on 8989, and MLDonkey
on 4081. The main `https://<machine>.<tailnet>.ts.net/` address opens the
dashboard; each app keeps its own port. It never replaces another target on a
port and stops before sudo if one exists. Other app links use their existing
protocols.

The network category runs `os/linux/setup/system/check-network.sh` (which can
also be called directly) and is part of a full `syscheck` run when Tailscale is
installed. Under `sudo syscheck`, it runs as the invoking user. It checks
systemd-resolved, Tailscale DNS, Chrome's DNS policy, and that every HTTPS
address Tailscale Serve publishes answers; it knows no app names or ports.
`--fix` requests sudo, repairs the systemd-resolved symlink if needed, and makes
Chrome use system DNS; it never changes Tailscale Serve.
VPN profiles and Chrome Enhanced Protection are preserved. Chrome's
custom Secure DNS is disabled through a local policy so private VPN names can
resolve; reload `chrome://policy` afterward. Chrome will display its managed
browser indicator. Remove `/etc/opt/chrome/policies/managed/90-env-system-dns.json`
to undo the Chrome policy. Existing policy files and a replaced resolv.conf
are backed up. Inactive VPNs and other devices require their own checks.

Check systemd health separately from SSD and performance tuning:

```bash
syscheck --category systemd
```

This checks both system and user managers for failed units, invalid or stale
loaded configuration, enabled but inactive timers, and Quadlet recovery/update
settings. User containers also trigger a lingering check. Each concern has its
own check function. These diagnostics are also included in the full report and
remain read-only even with `--fix`; existing SSD checks and repairs are unchanged.
Run `python3 tests/test-syscheck.py` to test the diagnostics with mock managers.

Storage diagnostics distinguish absent devices and missing read permissions from
discard misconfiguration. Faillock checks count valid failure records, not table
headings; records alone do not prove a current lockout. `--fix` keeps its existing
reset behavior for the effective account shown in the report, but skips empty
tallies. Test these cases with `python3 tests/test-syscheck-detection.py`.

App Quadlets use `Restart=on-failure` with a five-second delay and at most five
starts within a minute. Apply edits with `systemctl --user daemon-reload`;
services stopped intentionally stay stopped, and repeated failures hit the
start limit rather than looping indefinitely.

App install/update commands also link `apps/media.network` for containers that
require it. An existing conflicting network file is preserved and stops setup
before service reload/restart; removing one app leaves the shared network intact.

For Pulse's encrypted media disk, run `sudo ./os/linux/setup/system/setup-media-disk.sh` once.
It installs a polkit rule allowing only `roarc` in an active local session to
unlock/mount the specific media disk through Nautilus without an administrator
prompt. The encryption passphrase is still required. It also repairs the media
export if the disk is currently mounted. Boot-time unlocking and the `noauto`
fstab settings stay unchanged. `syscheck` leaves unmounted `noauto` exports
alone, and detects binds still pointing at the underlying SSD directory after
the encrypted disk is unlocked. Test with `node tests/test-media-disk.cjs` and
`python3 tests/test-export-mount.py`.

## Shell Initialization

- **Login shells** (zsh, bash): source `~/.profile` → all aliases/functions and OS overlays
- **Interactive shells**: source `~/.zshrc` or `~/.bashrc` (both source `~/.profile`) → includes NVM, GPG, custom PATH

Shared defaults live in `os/unixlike/profile`; Linux-only defaults such as
`OLLAMA_VULKAN` live in `os/linux/profile`. Put personal values such as `GOPRIVATE`
in the ignored root `.env` (see `.env.example`). The loader reads it before the
profiles, then reads `~/workspace/.profile` last for local overrides. Setup
scripts are always explicit; loading a profile never runs its `setup/` directory.

## OS-Specific Setup

**Linux:**
- Creates `~/.local/share/{icons,fonts}`
- Configures XDG user directories
- Manages immutable attributes on `user-dirs.dirs` to prevent accidental edits
- Links VSCode settings to `~/.config/Code/User/`

**macOS:**
- Links `Code` to `~/Library/Application Support/Code/`
- Links the reviewed CLI/terminal configs to `~/.config/`; Linux desktop configs
  are skipped. The explicit mapping is in `lib/install.sh` and is shared by the
  installer and doctor. Existing links from older installs are not migrated or
  deleted automatically.

## Adding Tools

Place shared everyday commands in `os/unixlike/bin/`; Linux-only commands belong
in `os/linux/bin/`, and OS/distro overrides in their own `os/<platform>/bin/`.
The shell profile adds these directories to your PATH. Keep each command directory
flat. Put setup in `os/<platform>/setup/`, grouped into `tools/`, `shell/`,
`desktop/`, `system/`, or `storage/` as needed. Root `setup/` is for repository
bootstrap and Git hooks. Use
`install-*` for software installation, `setup-*` for configuration, and `check-*`
for diagnostics. Shell setup scripts use `.sh`, Python scripts `.py`; ordinary
commands keep extensionless names. Do not repeat the platform in setup filenames; for example,
`os/linux/setup/tools/install-helm.sh`. Routine storage commands such as
`btrfs-status` and `zfs-export` belong in the appropriate profile’s `bin/`. Update callers when moving a file; do not leave alias files
or repository symlinks behind.

After pulling a layout change, reload your current shell with `. "$HOME/.profile"`
so interactive commands use the current directories. Repository scripts resolve
their own helpers from the checkout instead of relying on that shell refresh.
Check those calls with `python3 tests/test-command-paths.py` and Gentoo maintenance
with `python3 tests/test-usys.py`; both use disposable mocks, without installing
packages or sending notifications. Run `python3 tests/run.py` for all checks.

## Customization

Create OS/distro profiles for machine-family settings:
- `os/unixlike/profile` for shared Linux/macOS settings
- `os/linux/profile` for generic Linux exports/aliases
- `os/macosx/profile` for macOS-specific exports/aliases
- `os/<distro>/profile` for distro-specific overrides (Ubuntu/Arch/Gentoo)

To find your distro ID used by profile OS detection:
```bash
grep '^ID=' /etc/os-release
```

---

These are personal dotfiles provided as-is. Feel free to adapt the structure for your own setup.

The `vim` command intentionally prefers Neovim. When Neovim is unavailable it
finds the next Vim executable on PATH, skipping itself and links to itself.
The agent initialization helper is `gpg-agent-start`; `gpg-agent` resolves to
the installed GnuPG executable, so the helper cannot recursively invoke itself.
