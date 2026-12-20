# Shared shell helpers

Source only the helpers a caller needs. These files define functions; callers
choose when to run them and retain control over error handling and privileges.

| File | Purpose and platform |
| --- | --- |
| `shell.sh` | Common utilities for sh/Bash/Zsh on Linux and macOS: `echoc`, `einfo`, `eok`, `edry`, `ewarn`, `eerror`, `ask`, `has_command`, `require_commands`, `require_os`, `require_arch`, `is_root`, `run_as_root`. |
| `install.sh` | Backup, link, dry-run, and config-destination helpers. Source `shell.sh` first. |
| `linux.sh` | Linux-only helpers, currently `is_distro` (matches the exact `/etc/os-release` ID). Only auto-loaded on Linux. |
| `apps.sh` | App onboarding and Quadlet lifecycle helpers. Linux with a systemd user manager and Podman; app entrypoints use `sh`. |

For example, a script can load just the common utilities:

```sh
. "$ENV_HOME/lib/shell.sh"
has_command git || { eerror 'git is required'; exit 1; }
einfo 'Ready'
```

`is_root` exits with an error for a non-root caller; `run_as_root "$@"` delegates
the current script to sudo when needed, preserving arguments and exit status.
These UID checks work on both Linux and macOS. `echoc COLOR TEXT` renders ANSI
color and backslash escapes; the named log helpers print message text literally.

App lifecycle helpers use the caller's `APP_DIR`, `NAME`, `IMAGE`, and
`QUADLET_DIR`. App-specific setup and command dispatch stay in `apps/<app>/run.sh`.
`remove_app` preserves the old stop/disable/unlink/container-removal sequence;
apps whose `stop` only stops a service continue to call systemctl directly.
Required `media.network` links are installed before service reload. Conflicting
network and app definitions are preserved and reported; app removal leaves the network.
`apps/apps.sh` adds bulk management and a refreshed inventory around these
entrypoints; see `apps/README.md` for enabled-state and native-service handling.

`backup_file` stores replacements in unique `<path>.before-env.*/original`
directories. `install_link` leaves correct links unchanged and refuses missing
sources. `config_destination` gives the installer and doctor the same explicit
macOS config selection; Linux keeps the full config directory selection.

Canonical commands use lowercase hyphenated names without an extension. Shell
setup scripts and sourced libraries use `.sh`; Python setup scripts use `.py`.
Use only canonical file paths. Repository symlinks and compatibility aliases are
not retained; installer-created home links are separate from repository contents.

Setup scripts call `require_os`, `require_arch`, and `require_commands` before
changes. These helpers return failure; callers use `|| exit 1` to stop safely.
