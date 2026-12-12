#!/usr/bin/env sh

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_commands curl tar || exit 1

url=$("$repo_dir/os/unixlike/bin/github-latest" "golangci/golangci-lint") || exit 1

if [ -z "$url" ]; then
  echo "Failed to get latest version of golangci-lint"
  exit 1
fi

# if the command golang-ci-lint is already installed, print prev version
if command -v golangci-lint >/dev/null; then
  echo "golangci-lint is already installed"
  golangci-lint --version
fi

mkdir -p "$HOME/.local/bin"
curl -sL "$url" | tar -xz --strip-components=1 -C "$HOME"/.local/bin

echo "golangci-lint installed to $HOME/.local/bin/golangci-lint"

"$HOME/.local/bin/golangci-lint" --version
