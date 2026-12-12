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
- Symlink config files from `dotfiles/config/*` to `~/.config/` (or `~/Library/Application Support/` on macOS)
- Setup Oh My Zsh if available

## Structure

```
bin/              # Executable scripts added to PATH (install-*, convert-*, etc.)
dotfiles/         # Home directory configs
  config/         # XDG config files symlinked to ~/.config
  local/          # User-local data (icons, fonts, applications)
  systemd/        # Systemd user services
  shell/          # Sourced shell aliases and shared functions
  profile         # Shell environment (sourced by all shells)
  zshrc           # Zsh config
  bashrc          # Bash config
  gitconfig       # Git config
setup/            # Installation, configuration, and repair entrypoints
  systemd/        # System service templates and their installers
tests/            # Setup and system-check regression tests
apps/             # App containers, configuration, and lifecycle scripts
scripts/          # Storage and container workflows
os/               # OS/distro-specific overlays
  linux/          # Generic Linux profile/bin (always loaded on Linux)
  macos/          # macOS profile/bin
  ubuntu/         # Ubuntu-specific overrides
  archlinux/      # Arch-specific overrides
  gentoo/         # Gentoo-specific overrides
etc/              # System-level configs (libinput, etc.)
dotfiles/profile  # Environment initialization (sourced by shells)
install.sh        # Setup script
```

## Environment

`dotfiles/profile` is sourced by shells and sets up:
- `$ENV_HOME` — repo root directory
- `$PATH` — includes `bin/` and OS/distro-specific `bin/`
- Global aliases and functions from `dotfiles/shell/`
- OS/distro profile overlays if available
- `$ENV_OS` / `$ENV_DISTRO` — resolved runtime platform values

OS and distro detection is automatic via `$OSTYPE` (or `uname -s`) and `/etc/os-release`.
Load order:
1. `os/macos/profile` on macOS, or
2. `os/linux/profile` on Linux, then `os/<distro>/profile` if present.

Setup entrypoints are listed in [setup/README.md](setup/README.md). Invoke them
individually as needed; the root installer remains `./install.sh`.

## Tracking New Configs

Use `dotfiles-track-config` to add a new config folder to version control:

```bash
dotfiles-track-config ~/.config/nvim
dotfiles-track-config ~/.ssh
dotfiles-track-config ~/.mytool
```

This will:
1. Move the folder into `dotfiles/config/<name>`
2. Create a symlink from the original location back to the repo
3. Print the git command to commit it

Then run `./install.sh` on other machines to recreate the symlinks.

## Gentoo system updates

Run `usys` as your normal user; individual system steps request sudo, while
Flatpak user updates run under your account. `usys --help` shows usage.
The updater shows purple numbered headings, elapsed times, and a final summary. Output
has no color when redirected or when `NO_COLOR` is set.

The existing maintenance sequence includes a hard reset and clean of
`/var/lib/repos/gentoo`, interactive package updates and configuration review,
Portage maintenance, distfile/package cleanup, and Flatpak updates. Local edits
and untracked files in the Gentoo tree can be discarded. The script verifies
the repository location before resetting it; if verification fails, reset and
clean are skipped. Other failed steps are listed with their exit codes, and
maintenance continues, including cleanup after an unsuccessful upgrade.
The final summary counts successes, failures, and skipped steps; the script
exits 1 if any step failed. Ctrl-C still stops the run. Completed steps are
not rolled back or automatically skipped on the next run.
Account and group checks are read-only. `pwck --quiet` suppresses advisory
warnings such as missing service-account home directories; account database
errors are still reported as failed steps.

Before package updates and metadata repair, `usys` runs `getuto` and restores
verification access to `/etc/portage/gnupg`: directory mode `755`, with read
access to `pubring.kbx` and `trustdb.gpg`. Portage verifies signatures as an
unprivileged user, so mode `700` blocks verification even when invoked with
sudo. The permission changes are not recursive: private keys and the local
trust-key password retain their existing permissions. Signature verification
remains enabled. To reapply just this repair, run:

```bash
sudo getuto
sudo chmod 755 /etc/portage/gnupg
sudo chmod a+r /etc/portage/gnupg/pubring.kbx /etc/portage/gnupg/trustdb.gpg
```

The source is `os/gentoo/bin/usys`, already on PATH through the Gentoo overlay;
no separate installation is needed after updating this checkout. Validate with
`bash -n os/gentoo/bin/usys` and `python3 tests/test-usys.py` as a normal user.
The regression test mocks privileged commands and does not update the host.

## Validation & Preview

Preview changes without applying them:

```bash
./install.sh --dry-run
```

Validate links and dependencies:

```bash
dotfiles-doctor
dotfiles-doctor --fix
```

Install the small service dashboard, then check Linux DNS and service HTTPS:

```bash
./apps/dashboard/run.sh install
./setup/check-network.sh
./setup/check-network.sh --fix
```

`--fix` requests sudo, repairs the systemd-resolved symlink if needed, makes
Chrome use system DNS, and enables persistent Tailscale Serve HTTPS for the
dashboard on port 443, Sonarr on 8989, and MLDonkey on 4081. The main
`https://<machine>.<tailnet>.ts.net/` address opens the dashboard; each app keeps
its own port. The script restarts Sonarr with its HTTP backend on loopback so
Tailscale can handle HTTPS on 8989. Other app links use their existing protocols.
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

For Pulse's encrypted media disk, run `sudo ./setup/setup-media-disk.sh` once.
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

Environment variables for LLM tools and work-related settings (GOPRIVATE, etc.) are set in `dotfiles/profile`.

## OS-Specific Setup

**Linux:**
- Creates `~/.local/share/{icons,fonts}`
- Configures XDG user directories
- Manages immutable attributes on `user-dirs.dirs` to prevent accidental edits
- Links VSCode settings to `~/.config/Code/User/`

**macOS:**
- Links VSCode settings to `~/Library/Application Support/Code/User/`
- Uses macOS-appropriate config directories

## Adding Tools

Place executable shell scripts or binaries in `bin/` to make them available system-wide.
Run `./install.sh` to add them to `$PATH`.

## Customization

Create OS/distro profiles for machine-family settings:
- `os/linux/profile` for generic Linux exports/aliases
- `os/macos/profile` for macOS-specific exports/aliases
- `os/<distro>/profile` for distro-specific overrides (Ubuntu/Arch/Gentoo)

To find your distro ID used by profile OS detection:
```bash
grep '^ID=' /etc/os-release
```

---

These are personal dotfiles provided as-is. Feel free to adapt the structure for your own setup.
