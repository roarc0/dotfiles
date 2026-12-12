#!/usr/bin/env bash

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_os Linux || exit 1
require_commands btrfs mountpoint || exit 1
# Show the status of a Btrfs filesystem.
# Usage: sudo ./status.sh [mountpoint]

set -euo pipefail

MNT="${1:-/mnt/zohar}"

echo "=== Known Btrfs filesystems ==="
btrfs filesystem show

echo ""
if mountpoint -q "$MNT"; then
    echo "=== Filesystem mounted at $MNT ==="
    btrfs filesystem show "$MNT"
    echo ""
    echo "=== Mounted usage for $MNT ==="
    btrfs filesystem usage -T "$MNT"
    echo ""
    echo "=== Subvolumes ==="
    btrfs subvolume list "$MNT"
else
    echo "=== Mount status ==="
    echo "'$MNT' is not mounted"
fi