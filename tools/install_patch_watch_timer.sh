#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
UNIT_DIR=${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user
SERVICE=$ROOT/systemd/speedy-patch-watch.service
TIMER=$ROOT/systemd/speedy-patch-watch.timer

usage() {
  cat <<'EOF'
Usage: tools/install_patch_watch_timer.sh [install|check|remove]

install  link the repo units into ~/.config/systemd/user and enable the timer
check    verify unit links and timer status
remove   disable and unlink the user timer units (does not remove report/state files)
EOF
}

check() {
  grep -q '^OnUnitActiveSec=48h$' "$TIMER"
  systemd-analyze verify "$SERVICE" "$TIMER" >/dev/null
  if [[ -L "$UNIT_DIR/speedy-patch-watch.service" ]] && [[ -L "$UNIT_DIR/speedy-patch-watch.timer" ]]; then
    printf 'units=linked\n'
  else
    printf 'units=missing\n'
    return 1
  fi
  if systemctl --user is-enabled speedy-patch-watch.timer >/dev/null 2>&1; then
    printf 'timer=enabled\n'
  else
    printf 'timer=disabled\n'
    return 1
  fi
  if systemctl --user is-active speedy-patch-watch.timer >/dev/null 2>&1; then
    printf 'timer=active\n'
  else
    printf 'timer=inactive\n'
    return 1
  fi
}

cmd=${1:-install}
case "$cmd" in
  install)
    mkdir -p "$UNIT_DIR"
    ln -sfn "$SERVICE" "$UNIT_DIR/speedy-patch-watch.service"
    ln -sfn "$TIMER" "$UNIT_DIR/speedy-patch-watch.timer"
    systemctl --user daemon-reload
    systemctl --user enable --now speedy-patch-watch.timer
    check
    ;;
  check)
    check
    ;;
  remove)
    systemctl --user disable --now speedy-patch-watch.timer >/dev/null 2>&1 || true
    rm -f "$UNIT_DIR/speedy-patch-watch.service" "$UNIT_DIR/speedy-patch-watch.timer"
    systemctl --user daemon-reload
    printf 'units=removed\n'
    ;;
  -h|--help|help)
    usage
    ;;
  *)
    usage >&2
    exit 2
    ;;
esac
