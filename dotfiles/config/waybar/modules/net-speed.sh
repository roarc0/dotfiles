#!/bin/sh
repo_dir=$(CDPATH= cd -- "$(dirname -- "$0")/../../../.." && pwd)
exec "$repo_dir/os/linux/bin/net-speed" wlan0
