#!/usr/bin/env bash

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_os Linux || exit 1
require_arch x86_64 || exit 1
require_commands wget docker || exit 1

DEST_DIR=$HOME/.docker/cli-plugins
mkdir -p "$DEST_DIR" >/dev/null 1>&2

DEST=$DEST_DIR/docker-compose
URL=https://github.com/docker/compose/releases/latest/download/docker-compose-linux-x86_64
wget -q --show-progress -O "$DEST" $URL
chmod +x "$DEST"
#ln -sf "$DEST" "$HOME"/.local/bin >/dev/null 1>&2
docker compose version

DEST=$DEST_DIR/docker-buildx
URL=https://github.com/docker/buildx/releases/download/v0.31.1/buildx-v0.31.1.linux-amd64
wget -q --show-progress -O "$DEST" $URL
chmod +x "$DEST"
#ln -sf "$DEST" "$HOME"/.local/bin >/dev/null 1>&2
docker buildx version
