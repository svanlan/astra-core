#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")"
operation=${1:?Usage: optimize.sh apply|rollback|metrics ATLAS_SERIAL PRIVATE_STATE_DIRECTORY}
serial=${2:?Specify the connected ATLAS serial}
state=${3:?Specify a private state directory}
case "$state" in /*) ;; *) echo "Use an absolute state directory." >&2; exit 2;; esac
a() { adb -s "$serial" "$@" </dev/null; }
home() { a shell cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME | tr -d '\r' | tail -1; }
package_state() {
    a shell dumpsys package "$1" | tr -d '\r' |
      sed -n 's/.*User 0:.* enabled=\([0-4]\) .*/\1/p' | head -1
}
battery() { a shell cmd deviceidle whitelist | tr -d '\r' | grep -Eq '^(user|system|system-excidle),org\.astra\.terminal,'; }
alias=org.astra.terminal/org.astra.terminal.ApplianceHome
test "$(a shell getprop ro.product.model | tr -d '\r')" = SM-X230
test "$(a shell am get-current-user | tr -d '\r')" = 0
mkdir -p "$state"
chmod 700 "$state"
case "$operation" in
  metrics)
    a shell 'printf "Installed: "; pm list packages | wc -l; printf "Enabled: "; pm list packages -e | wc -l; printf "Processes: "; ps -A | wc -l; grep -E "MemTotal:|MemAvailable:" /proc/meminfo; df -k /data | tail -1'
    ;;
  apply)
    a shell dumpsys package org.astra.terminal | grep -Eq 'versionCode=5[4-9]|versionCode=[6-9][0-9]|versionCode=[0-9]{3,}'
    if [ ! -f "$state/home.before" ]; then
      previous=$(home)
      case "$previous" in com.sec.android.app.launcher/*) ;; *) echo "Unexpected existing Home application: $previous" >&2; exit 1;; esac
      printf '%s\n' "$previous" >"$state/home.before"
    fi
    if [ ! -f "$state/battery.before" ]; then
      if battery; then echo exempt; else echo normal; fi >"$state/battery.before"
    fi
    : >>"$state/packages.before"
    a shell run-as org.astra.terminal cmd package enable --user 0 "$alias"
    a shell cmd package set-home-activity --user 0 "$alias"
    case "$(home)" in org.astra.terminal/*) ;; *) echo "Android did not select ASTRA as Home." >&2; exit 1;; esac
    if ! battery; then a shell cmd deviceidle whitelist +org.astra.terminal; fi
    battery
    while IFS= read -r package; do
      [ -n "$package" ] || continue
      original=$(package_state "$package")
      case "$original" in 0|1) ;; *) continue;; esac
      if ! grep -q "^$package " "$state/packages.before"; then
        printf '%s %s\n' "$package" "$original" >>"$state/packages.before"
      fi
      a shell pm disable-user --user 0 "$package"
    done <packages.txt
    ;;
  rollback)
    test -s "$state/home.before"
    a shell cmd package set-home-activity --user 0 "$(cat "$state/home.before")"
    a shell run-as org.astra.terminal cmd package default-state --user 0 "$alias"
    if [ "$(cat "$state/battery.before")" = normal ] && battery; then
      a shell cmd deviceidle whitelist -org.astra.terminal
    fi
    while read -r package original; do
      case "$original" in
        0) a shell pm default-state --user 0 "$package";;
        1) a shell pm enable --user 0 "$package";;
      esac
    done <"$state/packages.before"
    ;;
  *) echo "Choose apply, rollback, or metrics." >&2; exit 2;;
esac
