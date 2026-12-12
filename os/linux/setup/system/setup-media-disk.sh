#!/usr/bin/env bash

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_os Linux || exit 1
require_commands cmp install findmnt grep stat umount mount exportfs || exit 1
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo 'Run with sudo or pkexec to install the media disk policy.' >&2; exit 1; }
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
if ! cmp -s "$script_dir/49-media-disk.rules" /etc/polkit-1/rules.d/49-env-media-disk.rules; then
    install -D --backup=numbered -m 644 "$script_dir/49-media-disk.rules" /etc/polkit-1/rules.d/49-env-media-disk.rules
fi
echo 'Installed: local desktop access for roarc to unlock/mount the media disk.'

if ! findmnt --mountpoint /mnt/data --noheadings --output UUID | grep -Fxq '0f587967-4943-4732-94c8-6112433b1f0a'; then
    echo 'Media disk is not mounted; leaving the manual export untouched.'
    exit 0
fi
[[ -d /mnt/data/media && -d /export/media ]] || { echo 'Media directories are missing.' >&2; exit 1; }
if [[ $(stat -Lc '%d:%i' /mnt/data/media) == "$(stat -Lc '%d:%i' /export/media)" ]]; then
    echo 'Media export already points to the unlocked disk.'
    exit 0
fi
# Never force or lazily detach a busy export.
if findmnt --mountpoint /export/media >/dev/null; then
    umount /export/media
fi
mount --bind /mnt/data/media /export/media
exportfs -r
[[ $(stat -Lc '%d:%i' /mnt/data/media) == "$(stat -Lc '%d:%i' /export/media)" ]]
echo 'Media export now points to the unlocked encrypted disk.'
