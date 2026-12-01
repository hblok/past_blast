#!/usr/bin/env bash
# Make sure an X server answers on :99 (or :$1); start Xvfb if not. Asks the display itself: `pgrep -x Xvfb` also matched defunct servers and servers on other displays.
n=${1:-99}
up() { DISPLAY=:$n timeout 5 xdotool getdisplaygeometry >/dev/null 2>&1; }
up && exit 0
# a killed server that nobody reaps (container without a reaping init) keeps its lock "alive": Xvfb then refuses the number for good
pid=$(tr -d ' ' 2>/dev/null <"/tmp/.X$n-lock")
case $(ps -o stat= -p "${pid:-0}" 2>/dev/null) in ''|Z*) rm -f "/tmp/.X$n-lock" "/tmp/.X11-unix/X$n";; esac
Xvfb ":$n" -screen 0 1024x768x24 >/dev/null 2>&1 &
for _ in 1 2 3 4 5 6 7 8 9 10; do sleep 0.5; up && exit 0; done
echo "no X server on :$n" >&2; exit 1
