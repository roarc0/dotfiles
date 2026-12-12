#!/usr/bin/env sh

ENV_HOME="${ENV_HOME:-$(CDPATH= cd -- "$(dirname -- "$0")/../../../.." && pwd)}"
. "$ENV_HOME/lib/shell.sh"
. "$ENV_HOME/lib/install.sh"
require_commands npm || exit 1

mkdir -p $HOME/.npm >/dev/null 2>&1 || true

install_link "$ENV_HOME/dotfiles/npm/package.json" "$HOME/.npm/package.json"

cd $HOME/.npm || true
npm i
cd - || true
