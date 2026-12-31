#!/bin/bash
# burnwatch.sh: watch a disc burn from the outside and keep a record of it.
# MIT License, Copyright (c) 2026 Paul Richeson
#
# Run it in its own Terminal window before starting a burn; stop it with
# Control-C. It only listens: it never sends a command to the drive, so it is
# safe while a burn runs. Three things are followed, each line stamped and
# tagged, on screen and in logs/watch-DATE_TIME.log:
#
#   DR    macOS's disc recording log (~/Library/Logs/DiscRecording.log): the
#         burn's start, strategy, speed, and the drive's own error (sense) codes
#   KERN  kernel messages about the drive, its USB bridge and hub: resets,
#         disconnects, over-current, timeouts
#   USB   every few seconds, whether the hub, the bridge and the drive are still
#         on the bus (read from the I/O registry), and when that changes
#
# Usage: burnwatch.sh [-i SECONDS] [-o FILE] [-q]
#   -i  seconds between USB checks (default 5)
#   -o  the file to write (default logs/watch-DATE_TIME.log beside this script)
#   -q  quiet: write the file only

set -u
HERE=$(cd "$(dirname "$0")" && pwd)
EVERY=5 OUT="" QUIET=0
while getopts "i:o:qh" opt; do
	case $opt in
	i) EVERY=$OPTARG ;;
	o) OUT=$OPTARG ;;
	q) QUIET=1 ;;
	*) sed -n '2,22p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
	esac
done
[ -n "$OUT" ] || { mkdir -p "$HERE/logs"; OUT="$HERE/logs/watch-$(date +%Y-%m-%d_%H%M%S).log"; }
DRLOG=${BURNWATCH_DRLOG:-"$HOME/Library/Logs/DiscRecording.log"}   # the variable is for tests

# say TAG: stamp each line read and write it to the file (and the screen).
say() {
	while IFS= read -r line; do
		[ -n "$line" ] || continue
		line="$(date +%H:%M:%S) $1 $line"
		echo "$line" >>"$OUT"
		[ "$QUIET" = 1 ] || echo "$line"
	done
}

# usb_state: one line on what is on the bus now. Reads the registry only.
usb_state() {
	local tree hubs bridge drive speed
	tree=$(ioreg -p IOUSB -l -w0 2>/dev/null)
	hubs=$(printf '%s\n' "$tree" | grep -c '+-o USB2.0 HUB@')
	bridge=$(printf '%s\n' "$tree" | grep -o '+-o External@[0-9a-f]*' | head -1 | sed 's/+-o //')
	speed=$(printf '%s\n' "$tree" | grep -A12 '+-o External@' | sed -n 's/.*"UsbLinkSpeed" = \([0-9]*\).*/\1/p' | head -1)
	drive=$(ioreg -r -c IOBDServices -w0 2>/dev/null | grep -c IOBDServices)
	echo "hubs=$hubs bridge=${bridge:-GONE} link=$((${speed:-0} / 1000000))Mb/s drive=$([ "$drive" -gt 0 ] && echo present || echo GONE) power=$(pmset -g batt | sed -n "s/.*'\(.*\)'.*/\1/p")"
}

stop() {
	trap - INT TERM EXIT
	pkill -P $$ 2>/dev/null          # the followers: tail, log stream and their filters
	echo "$(date +%H:%M:%S) ---- watch stopped" >>"$OUT"
	[ "$QUIET" = 1 ] || echo "Saved: $OUT"
	exit 0
}
trap stop INT TERM EXIT

{
	echo "---- burn watch started $(date '+%Y-%m-%d %H:%M:%S')"
	echo "macOS $(sw_vers -productVersion), up since $(sysctl -n kern.boottime | sed 's/.*} //')"
	echo "$(usb_state)"
} | say '==  '

touch "$DRLOG"
tail -n 0 -F "$DRLOG" 2>/dev/null | say 'DR  ' &

/usr/bin/log stream --style compact --level default --predicate 'process == "kernel" AND (
	eventMessage CONTAINS "UJ240ES" OR eventMessage CONTAINS "IOUSBMassStorage" OR
	eventMessage CONTAINS "External@" OR eventMessage CONTAINS "HUB@" OR
	eventMessage CONTAINS "IOSCSIPeripheralDeviceType05" OR eventMessage CONTAINS "IOBDMedia" OR
	eventMessage CONTAINS[c] "overcurrent" OR eventMessage CONTAINS[c] "over-current" OR
	eventMessage CONTAINS "cableChangeOccurred" OR eventMessage CONTAINS "allocateDownstreamBusCurrent")' 2>/dev/null |
	grep --line-buffered -v -e '^Filtering' -e '^Timestamp' -e 'findPortPropertiesForRegistryEntry' |
	sed -l -E 's/^[0-9-]+ [0-9:.]+ +[A-Za-z]+ +kernel\[[^]]*\] //; s/^(.{240}).*/\1/' | say 'KERN' &

# The USB line is written when it changes, and once a minute anyway.
last="" n=0
while :; do
	now=$(usb_state)
	if [ "$now" != "$last" ] || [ $((n % (60 / EVERY > 0 ? 60 / EVERY : 1))) = 0 ]; then
		echo "$now$([ -n "$last" ] && [ "$now" != "$last" ] && echo '   <-- CHANGED')" | say 'USB '
	fi
	last=$now n=$((n + 1))
	sleep "$EVERY"
done
