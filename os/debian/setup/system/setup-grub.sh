#!/usr/bin/env sh

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_os Linux || exit 1
require_commands sed update-grub || exit 1

GRUB_CONFIG="/etc/default/grub"
[ -f $GRUB_CONFIG ] && sed -i 's/GRUB_TIMEOUT=[0-9]\+/GRUB_TIMEOUT=2/g' $GRUB_CONFIG
update-grub
