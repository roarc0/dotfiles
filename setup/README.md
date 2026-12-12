# Setup entrypoints

Run these individually for the settings you want to apply. The root `install.sh`
links user configuration and calls `setup-oh-my-zsh.sh`; it does not run every
script in this directory.

| Area | Entrypoint |
| --- | --- |
| DNS and service HTTPS | `check-network.sh` (`--check` or `--fix`) |
| Media disk permissions and export repair | `setup-media-disk.sh` (root required) |
| Shell setup | `setup-oh-my-zsh.sh`, `setup-zim.sh` |
| npm tools | `setup-npm.sh` (uses the shell environment's `install_link`) |
| Boot and temporary filesystem settings | `setup-grub.sh`, `setup-systemd.sh` (root required) |
| Desktop configuration | `setup-sway.sh`, `gnome-setup.sh` |
| System service templates/installers | `systemd/` |

Tests live in `../tests/`. Shared shell functions and aliases live in
`../dotfiles/shell/`; normal command entrypoints remain in `../bin/`.

## Review notes

- `gnome-setup.sh` adjusts text scaling and replaces the GTK4 CSS file;
  `../bin/setup-gnome` applies broader desktop preferences and installs a font.
  They remain separate because combining them would change what each command does.
- `systemd/` contains legacy templates, not automatically enabled services.
  `nethealth.timer` currently refers to `healthcheck.service`, which is not supplied
  here; review that mismatch before enabling it. The network restart timer also
  deliberately restarts NetworkManager on a failed connectivity check.
- Storage and container workflows remain under `../scripts/`. Its `old/` tools
  are retained until their users and replacements are established; their age alone
  is not evidence that they can be deleted.
