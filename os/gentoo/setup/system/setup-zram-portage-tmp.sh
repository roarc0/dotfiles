#!/usr/bin/env bash
# Puts PORTAGE_TMPDIR (/var/tmp/portage) on its own zram-backed filesystem.
#
# Why: /var/tmp is a plain tmpfs with no "size=" in fstab, so it's capped at
# ~50% of RAM. Big packages (llvm, rust, chromium, qtwebengine, ...) can blow
# past that, or past whatever free space is left on /, with ENOSPC mid-build.
# A dedicated zram device compresses the build tree in RAM, so it comfortably
# holds more than its logical size without touching disk or /etc/fstab.
#
# Idempotent: safe to re-run after bumping ZRAM_SIZE_MIB below; it rewrites
# the managed config block and reloads/remounts to apply it.
#
# Uses sys-apps/zram-generator's generic (non-swap) mount support:
# https://github.com/systemd/zram-generator

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# sudo doesn't preserve $ENV_HOME by default, so fall back to resolving it
# from this script's own location (env/os/gentoo/setup/system/<script>) if unset.
ENV_HOME="${ENV_HOME:-$(cd "$SCRIPT_DIR/../../../.." && pwd)}"

. "$ENV_HOME"/lib/shell.sh
is_root

ZRAM_CONF=/etc/systemd/zram-generator.conf
ZRAM_SIZE_MIB=25600 # 25 GiB target (reserves 4 GiB of RAM as a floor on smaller hosts)
MOUNT_UNIT=var-tmp-portage.mount
MARKER_BEGIN="# BEGIN zram-portage-tmp (managed by env/os/gentoo/setup/system/setup-zram-portage-tmp.sh)"
MARKER_END="# END zram-portage-tmp"
PACKAGE_USE_FILE=/etc/portage/package.use/zram-generator

if ! has_command emerge; then
    eerror "This script is Gentoo-only (needs emerge)."
    exit 1
fi

pkg_installed() {
    portageq has_version / "$1" >/dev/null 2>&1
}

ensure_pkg() {
    local pkg="$1"
    if pkg_installed "$pkg"; then
        eok "$pkg already installed"
    else
        einfo "Installing $pkg"
        emerge --ask n --quiet-build=y "$pkg" || {
            eerror "emerge $pkg failed"
            exit 1
        }
    fi
}

# zram-generator's "man" USE flag (on by default) pulls app-text/ronn-ng,
# which drags in the entire Ruby stack as a build dependency just to build
# man pages. Disable it -- no functional loss, just no man page installed.
if [ ! -f "$PACKAGE_USE_FILE" ] || [ "$(cat "$PACKAGE_USE_FILE")" != "sys-apps/zram-generator -man" ]; then
    einfo "Writing $PACKAGE_USE_FILE (disable 'man' USE flag to avoid pulling in Ruby)"
    echo "sys-apps/zram-generator -man" >"$PACKAGE_USE_FILE"
fi

# Tools this script (and the resulting setup) needs.
ensure_pkg sys-apps/zram-generator # provides the generator + setup service
ensure_pkg sys-apps/util-linux     # provides zramctl, findmnt used below

if ! modprobe -n -q zram && [ ! -d /sys/module/zram ]; then
    ewarn "Kernel module 'zram' doesn't look available (CONFIG_ZRAM)."
    ewarn "You may need to rebuild your kernel with zram support first."
fi

desired_block="$MARKER_BEGIN
[zram0]
zram-size = min(ram - 4096, $ZRAM_SIZE_MIB)
compression-algorithm = zstd
mount-point = /var/tmp/portage
fs-type = ext2
options = discard,X-mount.mode=1777
$MARKER_END"

config_changed=false

if [ -f "$ZRAM_CONF" ] && grep -qF "$MARKER_BEGIN" "$ZRAM_CONF"; then
    current_block=$(sed -n "/$MARKER_BEGIN/,/$MARKER_END/p" "$ZRAM_CONF")
    if [ "$current_block" = "$desired_block" ]; then
        eok "$ZRAM_CONF already up to date"
    else
        einfo "Updating managed [zram0] block in $ZRAM_CONF"
        tmp=$(mktemp)
        awk -v begin="$MARKER_BEGIN" -v end="$MARKER_END" -v block="$desired_block" '
            $0 == begin {print block; skipping=1; next}
            $0 == end {skipping=0; next}
            skipping {next}
            {print}
        ' "$ZRAM_CONF" >"$tmp" && mv "$tmp" "$ZRAM_CONF"
        config_changed=true
    fi
elif [ -f "$ZRAM_CONF" ] && grep -q '^\[zram0\]' "$ZRAM_CONF"; then
    ewarn "An unmanaged [zram0] section already exists in $ZRAM_CONF -- leaving it alone."
    ewarn "Remove it by hand first if you want this script to manage zram0."
else
    einfo "Writing $ZRAM_CONF"
    printf '%s\n' "$desired_block" >>"$ZRAM_CONF"
    config_changed=true
fi

einfo "Reloading systemd units (reruns generators)"
systemctl daemon-reload

if systemctl is-active --quiet "$MOUNT_UNIT"; then
    if [ "$config_changed" = true ]; then
        if pgrep -x emerge >/dev/null || pgrep -x ebuild >/dev/null; then
            eerror "emerge/ebuild is currently running -- refusing to remount $MOUNT_UNIT mid-build."
            eerror "Re-run this script once the build finishes."
            exit 1
        fi
        einfo "Config changed, restarting $MOUNT_UNIT to apply it"
        systemctl restart "$MOUNT_UNIT"
    else
        eok "$MOUNT_UNIT already active"
    fi
else
    einfo "Starting $MOUNT_UNIT"
    systemctl start "$MOUNT_UNIT"
fi

if systemctl is-active --quiet "$MOUNT_UNIT" && findmnt /var/tmp/portage >/dev/null 2>&1; then
    eok "/var/tmp/portage is mounted on zram:"
    findmnt /var/tmp/portage
    zramctl
else
    eerror "Failed to mount /var/tmp/portage on zram. Check: journalctl -xeu $MOUNT_UNIT"
    exit 1
fi
