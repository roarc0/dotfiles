INDENT="%1s"
GOOD=$(printf '\033[32;01m')
WARN=$(printf '\033[33;01m')
BAD=$(printf '\033[31;01m')
NORMAL=$(printf '\033[0m')

ask() {
  local yn
  while true; do
    printf '%s? (y/n) ' "$1" >&2
    IFS= read -r yn || return 1
    case $yn in
    [Yy]*)
      return 0
      ;;
    [Nn]*)
      return 1
      ;;
    esac
  done
}

echoc() {
  echo -e "\E["$1"m$2\E[0m"
}

einfo() {
  printf "${GOOD}[INFO]${NORMAL}${INDENT}$*\n"
}

eok() {
  printf "${GOOD}[OK]${NORMAL}${INDENT}$*\n"
}

edry() {
  printf "${WARN}[DRY]${NORMAL}${INDENT}$*\n"
}

ewarn() {
  printf "${WARN}[WARN]${NORMAL}${INDENT}$*\n" >&2
}

eerror() {
  printf "${BAD}[ERROR]${NORMAL}${INDENT}$*\n" >&2
}

run_as_root() {
  if [ "$(id -u)" != 0 ]; then
    if [ -t 1 ]; then
      sudo "${ZSH_ARGZERO:-$0}" "$@"
      exit $?
    fi
    eerror 'Please run as root (no interactive terminal for sudo).'
    exit 1
  fi
}

is_root() {
  if [ "$(id -u)" != 0 ]; then
    eerror "Please run as root."
    exit 1
  fi
}

is_distro() {
  grep -qi "$1" /etc/os-release
  return $?
}

has_command() {
  type "$1" &>/dev/null
}

action_prefix() {
  local tag="$1"
  local icon=""
  local color=""
  local reset=""
  local color_on=false
  local emoji_on=false

  # Color control:
  # - disable with NO_COLOR
  # - enable with DOTFILES_COLOR=1 / FORCE_COLOR=1 / CLICOLOR_FORCE=1
  # - otherwise auto-detect terminal colors
  if [ -z "${NO_COLOR:-}" ]; then
    if [ "${DOTFILES_COLOR:-}" = "1" ] || [ "${FORCE_COLOR:-}" = "1" ] || [ "${CLICOLOR_FORCE:-}" = "1" ]; then
      color_on=true
    elif command -v tput >/dev/null 2>&1; then
      if [ "$(tput colors 2>/dev/null || echo 0)" -ge 8 ]; then
        color_on=true
      fi
    fi
  fi

  # Emoji control:
  # - disable with DOTFILES_EMOJI=0
  # - enable with DOTFILES_EMOJI=1
  # - otherwise use UTF-8 locale auto-detection
  if [ "${DOTFILES_EMOJI:-}" = "1" ]; then
    emoji_on=true
  elif [ "${DOTFILES_EMOJI:-}" = "0" ]; then
    emoji_on=false
  else
    case "${LC_ALL:-${LC_CTYPE:-${LANG:-}}}" in
    *UTF-8*|*utf8*) emoji_on=true ;;
    esac
  fi

  if [ "$color_on" = true ]; then
      reset=$(printf '\033[0m')
      case "$tag" in
      LINK) color=$(printf '\033[32;1m') ;;
      UNLINK) color=$(printf '\033[33;1m') ;;
      esac
  fi

  if [ "$emoji_on" = true ]; then
    case "$tag" in
    LINK) icon="🔗 " ;;
    UNLINK) icon="🔓 " ;;
    BACKUP) icon="📦 " ;;
    esac
  fi

  printf "%s%s[%s]%s" "$icon" "$color" "$tag" "$reset"
}

backup_file() {
  local backup
  backup=$(mktemp -d "${1}.before-env.XXXXXX") || return 1
  if ! mv "$1" "$backup/original"; then
    rmdir "$backup" 2>/dev/null || true
    return 1
  fi
  printf '%s %s => %s/original\n' "$(action_prefix BACKUP)" "$1" "$backup"
}

# macOS configs are opt-in: desktop-specific Linux configs must not be installed.
config_destination() {
  local name
  name=$(basename "$1")
  if [ "$2" = true ]; then
    case "$name" in
      Code) printf '%s\n' "$HOME/Library/Application Support/Code"; return ;;
      alacritty|bat|golangci-lint.yaml|gradle|htop|k9s|kitty|mpv|wget) ;;
      *) return 1 ;;
    esac
  fi
  printf '%s\n' "$HOME/.config/$name"
}

install_link() {
  local p_link

  p_link="$(action_prefix LINK)"
  [ -e "$1" ] || { eerror "Missing link source: $1"; return 1; }
  if [ -L "$2" ] && [ "$(readlink "$2")" = "$1" ]; then
    return 0
  fi
  if [ -e "$2" ] || [ -L "$2" ]; then
    backup_file "$2" || return 1
  fi
  printf "%s %s => %s\n" "$p_link" "$1" "$2"
  ln -s "$1" "$2"
}

run_or_print() {
  local msg="$1"
  shift

  if [ "${DRY_RUN:-false}" = true ]; then
    edry "$msg"
    return 0
  fi

  "$@"
}

link_or_print() {
  local src="$1"
  local dest="$2"

  if [ "${DRY_RUN:-false}" = true ]; then
    edry "$(action_prefix LINK) $src => $dest"
    return 0
  fi

  install_link "$src" "$dest"
}

unlink_or_print() {
  local dest="$1"

  if [ "${DRY_RUN:-false}" = true ]; then
    edry "$(action_prefix UNLINK) $dest"
    return 0
  fi

  if [ -L "$dest" ]; then
    printf "%s %s\n" "$(action_prefix UNLINK)" "$dest"
    unlink "$dest" >/dev/null
  fi
}
