#!/usr/bin/env sh

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_os Linux || exit 1
require_arch x86_64 || exit 1
require_commands wget sudo apt-get || exit 1

wget https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb
sudo apt-get install ./cloudflared-linux-amd64.deb
cloudflared -v
rm cloudflared-linux-amd64.deb
