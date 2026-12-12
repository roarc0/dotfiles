# Shared shell helpers

Source only the helpers a caller needs. These files define functions; callers
choose when to run them and retain control over error handling and privileges.

| File | Purpose and platform |
| --- | --- |
| `shell.sh` | Existing shell output, link/install, and privilege helpers used by shell profiles and installers. Used with Bash/Zsh on Linux and macOS; callers of privilege or distro helpers must check applicability. |
| `apps.sh` | App onboarding and Quadlet lifecycle helpers. Linux with a systemd user manager and Podman; app entrypoints use `sh`. |

App lifecycle helpers use the caller's `APP_DIR`, `NAME`, `IMAGE`, and
`QUADLET_DIR`. App-specific setup and command dispatch stay in `apps/<app>/run.sh`.
`remove_app` preserves the old stop/disable/unlink/container-removal sequence;
apps whose `stop` only stops a service continue to call systemctl directly.
Required `media.network` links are installed before service reload. Conflicting
network definitions are preserved and reported; app removal leaves the network.

`backup_file` stores replacements in unique `<path>.before-env.*/original`
directories. `install_link` leaves correct links unchanged and refuses missing
sources. `config_destination` gives the installer and doctor the same explicit
macOS config selection; Linux keeps the full config directory selection.

Canonical commands use lowercase hyphenated names without an extension. Shell
setup scripts and sourced libraries use `.sh`; Python setup scripts use `.py`.
The previous renamed command and library
paths remain as relative compatibility symlinks, with one implementation each.
