# Gentoo system updates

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
The Flatpak helper is resolved relative to this checkout, so shells with an
old PATH still work. To retry only the Flatpak step, run as your normal user:

```bash
"$HOME/env/os/linux/bin/flatpak-update"
```

Account and group checks are read-only. `pwck --quiet` suppresses advisory
warnings such as missing service-account home directories; account database
errors are still reported as failed steps.

Before `emaint`, `usys` retires obsolete failed-merge records only when the old
version is unavailable in the repositories, a newer version was installed
after the failure, and any `-MERGING-` directory is empty. It backs up the
tracking file and removed empty directories under
`/var/lib/portage/failed-merges-backup-*`; unresolved records stay visible to
`emaint`. This does not uninstall packages or change the world file. Reapply
with `sudo python3 os/gentoo/bin/clean-failed-merges`, then check with
`emaint merges --check`. Backups preserve the original tracking file and VDB
directory layout for manual restoration if needed. Run
`python3 tests/test-clean-failed-merges.py` on Gentoo to test the cleanup
against temporary package databases without changing the host.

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
