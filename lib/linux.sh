# Linux-only helpers. Source explicitly or through the Linux profile branch.
is_distro() {
  [ "$(uname -s)" = Linux ] && [ -r /etc/os-release ] || return 1
  (
    . /etc/os-release
    [ "${ID:-}" = "$1" ]
  )
}
