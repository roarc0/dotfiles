#!/usr/bin/env sh

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_os Linux || exit 1
require_commands systemctl cp || exit 1
[ -f /usr/share/systemd/tmp.mount ] || { eerror 'Missing /usr/share/systemd/tmp.mount'; exit 1; }

cp /usr/share/systemd/tmp.mount /etc/systemd/system/tmp.mount
systemctl enable tmp.mount
systemctl start tmp.mount
