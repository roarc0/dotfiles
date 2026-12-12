#!/usr/bin/env bash

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_commands zpool zfs || exit 1
# Import a ZFS pool that was last used on another system.
# Usage: sudo ./import.sh [pool_name]
#   pool_name defaults to "zfs1"

set -euo pipefail

POOL="${1:-zfs1}"

echo "==> Scanning for importable pools..."
zpool import

echo ""
echo "==> Importing pool: $POOL"
zpool import -f "$POOL"

echo "==> Import complete. Pool status:"
zpool status "$POOL"

echo ""
echo "==> Mounted datasets:"
zfs list -r "$POOL"
