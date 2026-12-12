# ZFS Mount Scripts for QNAP TR-002

This directory contains Linux mount integration for a ZFS mirror pool (`zfs1`) originally
created on another system, hosted on a QNAP TR-002 USB enclosure with two disks.

## Setup (run once)

### 1. Set the mountpoint and import the pool

```bash
sudo "$ENV_HOME/os/unixlike/bin/zfs-mount"
```

This imports the pool with `-f` (required because it was last used on another
system) and sets its `mountpoint` property to `/mnt/zohar`. The mountpoint is
stored inside the pool itself, so it persists across reboots and re-imports
without any fstab entry.

### 2. Configure automatic mounting (boot + hot-plug)

```bash
sudo ./add-fstab.sh
sudo ./setup-udev.sh
```

This does two things:

**Boot-time:** enables the ZFS systemd services so the pool is automatically
imported and mounted whenever the system boots with the disks already plugged in:
- `zfs-import-cache.service` — imports known pools from the cache
- `zfs-mount.service` — mounts all ZFS datasets
- `zfs.target` — overall ZFS readiness target

**Hot-plug:** `setup-udev.sh` writes a udev rule requesting the mount unit
corresponding to the configured mountpoint. The fstab entry created by
`add-fstab.sh` supplies that unit and its ZFS import dependency; no separate
hot-plug helper script is installed.

Inspect it with `systemctl status mnt-zohar.mount` and
`journalctl -u mnt-zohar.mount` for the default mountpoint.

---

## Day-to-day scripts

### `zfs-status` — Check pool health and dataset usage

```bash
sudo "$ENV_HOME/os/unixlike/bin/zfs-status"              # all pools
sudo "$ENV_HOME/os/unixlike/bin/zfs-status" zfs1         # specific pool
```

Shows pool status, I/O stats, and a table of datasets with used/available space
and mountpoints.

### `zfs-export` — Safely disconnect the drives

```bash
sudo "$ENV_HOME/os/unixlike/bin/zfs-export"
```

Flushes all pending writes and marks the pool as cleanly exported. Always run
this before physically unplugging the enclosure to avoid the
`pool was last accessed by another system` warning on next import.

### `zfs-import` — Manually import the pool

```bash
sudo "$ENV_HOME/os/unixlike/bin/zfs-import"
```

Scans for available pools and imports `zfs1` with `-f`. Useful if the pool is
not imported automatically for any reason.

---

## Command locations

Routine `zfs-mount`, `zfs-import`, `zfs-export`, and `zfs-status` commands live in
`os/unixlike/bin/` and require ZFS tools. `zfs-backup-home` lives in
`os/linux/bin/` because it also uses Linux's `mountpoint` command. These moves
preserve the existing forced import, dataset mount, and backup behavior.

## Pool details

| Property | Value |
|---|---|
| Pool name | `zfs1` |
| Topology | mirror (2 disks) |
| Enclosure | QNAP TR-002 (USB) |
| Mountpoint | `/mnt/zohar` |
| Disk 0 | `usb-QNAP_TR-002_DISK00_51323335423031363433-0:0` |
| Disk 1 | `usb-QNAP_TR-002_DISK01_51323335423031363433-0:1` |
