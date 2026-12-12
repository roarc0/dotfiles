#!/usr/bin/env sh

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_os Linux || exit 1
require_commands curl unzip fc-cache || exit 1

if [ -z "$1" ]; then
  echo "Usage: $0 <font-name>"
  return 1
fi

mkdir -p ~/.fonts >/dev/null 2>&1

URL=$(curl -s https://api.github.com/repos/ryanoasis/nerd-fonts/releases/latest | grep "browser_download_url.*$1.zip" | cut -d '"' -f 4)
if [ -z "$URL" ]; then
  echo "Failed to fetch the latest $1 release URL."
  return 1
fi

FONT_ZIP="/tmp/$1.zip"
curl -#L "$URL" -o "${FONT_ZIP}"
unzip -oj "${FONT_ZIP}" '*.ttf' -d ~/.fonts

echo "Refreshing fc-cache"
fc-cache -fv ~/.fonts >/dev/null

rm "${FONT_ZIP}"
echo "$1 has been installed."
