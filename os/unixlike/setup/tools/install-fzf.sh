#!/usr/bin/env sh

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_commands github-latest curl tar || exit 1

FZF_URL=$(github-latest "junegunn/fzf")

INSTALL_DIR="$HOME/.local/bin"

TEMP_DIR=$(mktemp -d)

mkdir -p "$INSTALL_DIR"

curl -s -L "$FZF_URL" -o "$TEMP_DIR/fzf.tar.gz"
tar -xzf "$TEMP_DIR/fzf.tar.gz" -C "$TEMP_DIR"
mv "$TEMP_DIR/fzf" "$INSTALL_DIR/fzf"
rm -rf "$TEMP_DIR"

echo "fzf $FZF_VERSION installed successfully in $INSTALL_DIR"
fzf --version
