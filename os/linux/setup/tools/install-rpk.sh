#!/usr/bin/env sh

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_os Linux || exit 1
require_arch x86_64 || exit 1
require_commands curl unzip || exit 1

if command -v rpk >/dev/null 2>&1; then
  rpk --version
fi

curl --progress-bar -LO https://github.com/redpanda-data/redpanda/releases/latest/download/rpk-linux-amd64.zip
unzip -o rpk-linux-amd64.zip
rm rpk-linux-amd64.zip
chmod +x rpk

rpk --version
