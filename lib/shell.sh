# Common shell utilities for sh, Bash and Zsh on Linux/macOS.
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
  printf '\033[%sm%b\033[0m\n' "$1" "$2"
}

einfo() {
  printf '%s[INFO]%s %s\n' "$GOOD" "$NORMAL" "$*"
}

eok() {
  printf '%s[OK]%s %s\n' "$GOOD" "$NORMAL" "$*"
}

edry() {
  printf '%s[DRY]%s %s\n' "$WARN" "$NORMAL" "$*"
}

ewarn() {
  printf '%s[WARN]%s %s\n' "$WARN" "$NORMAL" "$*" >&2
}

eerror() {
  printf '%s[ERROR]%s %s\n' "$BAD" "$NORMAL" "$*" >&2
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

has_command() {
  command -v "$1" >/dev/null 2>&1
}

require_commands() {
  local command
  for command in "$@"; do
    has_command "$command" || { eerror "Required command not found: $command"; return 1; }
  done
}

require_os() {
  local current allowed
  current=$(uname -s) || return 1
  for allowed in "$@"; do
    [ "$current" != "$allowed" ] || return 0
  done
  eerror "Supported operating systems: $* (found $current)"
  return 1
}

require_arch() {
  local current allowed
  current=$(uname -m) || return 1
  for allowed in "$@"; do
    [ "$current" != "$allowed" ] || return 0
  done
  eerror "Supported architectures: $* (found $current)"
  return 1
}
