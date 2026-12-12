#!/usr/bin/env bash

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_os Linux || exit 1
require_commands cargo || exit 1

cargo_install() {
  if [[ $1 == *".git"* ]]; then
    printf "\033[31mInstalling %s from git\033[0m\n" "$1"
    if ! cargo install --git "$1"; then
      echo "Failed to install $1"
    fi
  else
    printf "\033[31mInstalling %s\033[0m\n" "$1"
    if ! cargo install "$1"; then
      echo "Failed to install $1"
    fi
  fi
}

packages=(
  https://github.com/russelltg/wl-screenrec.git
  https://github.com/elkowar/eww.git
  cargo-modules
  cargo-wgsl
  sccache
  tokei
  zoxide
  du-dust
  fd-find
  ripgrep
  ytop
  bandwhich
  delta
  procs
  eza
  mdbook
  mdbook-pdf
  alacritty
  deno
)

if command -v rustup &>/dev/null; then
  rustup update
fi

for package in "${packages[@]}"; do
  cargo_install $package
done
