#!/bin/bash
# eject.sh: find what is holding a disk open on macOS, and eject it.
# MIT License, Copyright (c) 2026 Paul Richeson
#
# macOS says "The disk wasn't ejected because one or more programs may be
# using it" and suggests logging out. This names the programs instead (by
# process id, with the files they hold), offers to stop them, and ejects.
# Written for macOS's own bash 3.2: no arrays.

set -u
ME=${SUDO_USER:-$(id -un)}
LIST=0 KILL=0 FORCE=0 TARGET=""

usage() {
	cat <<'EOF'
Usage: eject.sh                  list external disks and what holds each one open
       eject.sh [options] DISK   eject DISK: a volume name, /Volumes/NAME, disk4 or /dev/disk4

Options:
  -l, --list    only show what holds DISK open; don't eject
  -k, --kill    stop the programs holding DISK open without asking
  -f, --force   also kill programs that ignore a polite stop, then force the
                unmount (fine for a read-only disc; can lose unsaved writes)
  -h, --help    show this help

Only your own programs are stopped. Shells whose current folder is on the disk
are never stopped: type cd ~ in that window. Programs run by root, such as
Spotlight's mds, are invisible to lsof without sudo, but macOS still names them
when an eject is refused, and this script prints that name.
EOF
}

while [ $# -gt 0 ]; do
	case $1 in
	-l | --list) LIST=1 ;;
	-k | --kill) KILL=1 ;;
	-f | --force) FORCE=1 KILL=1 ;;
	-h | --help) usage; exit 0 ;;
	-*) echo "eject.sh: unknown option $1" >&2; usage >&2; exit 2 ;;
	*) TARGET=$1 ;;
	esac
	shift
done

# --- what is it --------------------------------------------------------------

# whole_disk ARG: print the whole disk (disk4) for a volume name, mount point or device.
whole_disk() {
	local arg=$1
	case $arg in
	/dev/*) arg=${arg#/dev/} ;;
	disk[0-9]*) ;;
	/*) ;;
	*) arg="/Volumes/$arg" ;;
	esac
	diskutil info -plist "$arg" 2>/dev/null | plutil -extract ParentWholeDisk raw -o - - 2>/dev/null
}

# disks_of DISK: the disk itself plus any APFS container synthesized from it.
disks_of() {
	echo "$1"
	diskutil list "$1" 2>/dev/null | grep -oE 'Container disk[0-9]+' | awk '{print $2}'
}

# mounts_of DISK...: mount points of every mounted volume on those disks.
mounts_of() {
	local d
	for d in "$@"; do
		mount | sed -n -E "s#^/dev/$d(s[0-9]+)? on (.*) \([^()]*\)\$#\2#p"
	done
}

# kind_of PID: thumbnail, spotlight, shell, finder, app or other.
kind_of() {
	local path
	path=$(ps -o comm= -p "$1" 2>/dev/null)
	case $path in
	*Thumbnail* | *thumbnail* | *QuickLook* | *quicklook*) echo thumbnail ;;
	*/mds | */mds_stores | *mdworker*) echo spotlight ;;
	-* | zsh | bash | sh | fish | tcsh | */zsh | */bash | */sh | */fish | */tcsh) echo shell ;;
	*/Finder.app/*) echo finder ;;
	*.app/*) echo app ;;
	*) echo other ;;
	esac
}

# name_of PID: a short name: the app's name, or the program's file name.
name_of() {
	local path
	path=$(ps -o comm= -p "$1" 2>/dev/null)
	case $path in
	*.app/*) echo "$path" | sed -E 's#^(.*/)?([^/]+)\.app/.*#\2#' ;;
	"") echo "(exited)" ;;
	*) basename "$path" ;;
	esac
}

# advice PID MOUNT: one line on what this program is and what to do about it.
advice() {
	case $(kind_of "$1") in
	thumbnail) echo "Finder's thumbnail maker (Quick Look). Safe to stop; macOS starts it again when needed." ;;
	spotlight) echo "Spotlight indexing the disk. Wait a minute, or turn indexing off: sudo mdutil -i off \"$2\"" ;;
	shell) echo "A shell whose current folder is on the disk. Type cd ~ in that window." ;;
	finder) echo "Finder. Close its windows on the disk; stopping it relaunches it." ;;
	app) echo "The app $(name_of "$1"). Quit it (Command-Q), or let this script stop it." ;;
	*) echo "The program $(name_of "$1")." ;;
	esac
}

# stoppable PID: yes if this script may stop it: yours, not a shell, not this script.
stoppable() {
	local owner
	owner=$(ps -o user= -p "$1" 2>/dev/null | tr -d ' ')
	[ "$owner" = "$ME" ] || return 1
	[ "$1" != $$ ] && [ "$1" != "$PPID" ] || return 1
	case $(kind_of "$1") in shell | spotlight) return 1 ;; esac
	return 0
}

# --- who holds it -------------------------------------------------------------

HOLDERS="" # pids holding the current disk open, space separated

# report_pid PID MOUNT [FILES]: print one holder.
report_pid() {
	local pid=$1 mnt=$2 files=${3:-} who
	who=$(ps -o user= -p "$pid" 2>/dev/null | tr -d ' ')
	printf '  PID %-6s %-28s user %s\n' "$pid" "$(name_of "$pid")" "${who:-?}"
	printf '             %s\n' "$(advice "$pid" "$mnt")"
	printf '             %s\n' "$(ps -o comm= -p "$pid" 2>/dev/null)"
	[ -n "$files" ] && printf '%s\n' "$files"
	case " $HOLDERS " in *" $pid "*) ;; *) HOLDERS="$HOLDERS $pid" ;; esac
}

# report MOUNT: print every program with a file open on MOUNT.
report() {
	local mnt=$1 lines pids pid files n
	lines=$(lsof -w -F pfn +f -- "$mnt" 2>/dev/null | awk '
		/^p/ { pid = substr($0, 2) }
		/^f/ { fd = substr($0, 2) }
		/^n/ { print pid "\t" fd "\t" substr($0, 2) }')
	if [ -z "$lines" ]; then
		echo "  Nothing you can see has it open."
		return
	fi
	pids=$(printf '%s\n' "$lines" | cut -f1 | sort -un)
	for pid in $pids; do
		kill -0 "$pid" 2>/dev/null || ps -p "$pid" >/dev/null 2>&1 || continue # exited meanwhile
		n=$(printf '%s\n' "$lines" | awk -F'\t' -v p="$pid" '$1 == p' | wc -l | tr -d ' ')
		files=$(printf '%s\n' "$lines" | awk -F'\t' -v p="$pid" '$1 == p {
			what = ($2 == "cwd") ? "current folder: " : ""
			printf "               %s%s\n", what, $3 }' | head -5)
		[ "$n" -gt 5 ] && files="$files
               ... and $((n - 5)) more"
		report_pid "$pid" "$mnt" "$files"
	done
}

# report_disk DISK: header plus holders for each mounted volume.
report_disk() {
	local disk=$1 mnts mnt
	mnts=$(mounts_of $(disks_of "$disk"))
	echo "$disk  $(diskutil info "$disk" 2>/dev/null | sed -n -E 's/^ *Device \/ Media Name: *//p')"
	if [ -z "$mnts" ]; then
		echo "  (no volumes mounted)"
		return
	fi
	printf '%s\n' "$mnts" | while IFS= read -r mnt; do
		echo " $mnt"
		report "$mnt"
	done
}

# --- no disk named: list them all ---------------------------------------------

if [ -z "$TARGET" ]; then
	disks=$(diskutil list external physical 2>/dev/null | grep -oE '^/dev/disk[0-9]+' | sed 's#/dev/##')
	if [ -z "$disks" ]; then
		echo "No external disks."
		exit 0
	fi
	for d in $disks; do
		report_disk "$d"
		echo
	done
	echo "To eject one: $0 NAME   (add --kill to stop what holds it; --help for more)"
	exit 0
fi

DISK=$(whole_disk "$TARGET")
if [ -z "$DISK" ]; then
	echo "eject.sh: no disk or volume called \"$TARGET\". Run $0 with nothing after it to list them." >&2
	exit 2
fi

MOUNTS=$(mounts_of $(disks_of "$DISK"))
echo "$DISK  $(diskutil info "$DISK" 2>/dev/null | sed -n -E 's/^ *Device \/ Media Name: *//p')"
FIRST_MOUNT=$(printf '%s\n' "$MOUNTS" | head -1)
while IFS= read -r mnt; do
	[ -n "$mnt" ] || continue
	echo " $mnt"
	report "$mnt"
done <<EOF
$MOUNTS
EOF

[ "$LIST" = 1 ] && exit 0

# --- stop the holders ---------------------------------------------------------

# stop_holders: TERM every stoppable holder, wait, then KILL stragglers if --force.
stop_holders() {
	local pids="" pid alive i
	for pid in $HOLDERS; do
		stoppable "$pid" && pids="$pids $pid"
	done
	[ -n "$pids" ] || return 0
	if [ "$KILL" = 0 ]; then
		if [ -t 0 ]; then
			printf 'Stop%s and eject? [y/N] ' "$(for p in $pids; do printf ' %s (%s)' "$p" "$(name_of "$p")"; done)"
			read -r answer
			case $answer in y | Y | yes | Yes) ;; *) echo "Left them running."; return 1 ;; esac
		else
			echo "Run again with --kill to stop:$pids"
			return 1
		fi
	fi
	echo "Stopping:$pids"
	kill -TERM $pids 2>/dev/null
	for i in 1 2 3 4 5 6 7 8 9 10; do
		alive=""
		for pid in $pids; do kill -0 "$pid" 2>/dev/null && alive="$alive $pid"; done
		[ -z "$alive" ] && return 0
		sleep 0.5
	done
	if [ "$FORCE" = 1 ]; then
		echo "Still running, killing:$alive"
		kill -KILL $alive 2>/dev/null
		sleep 0.5
		return 0
	fi
	echo "Still running:$alive (add --force to kill them)"
	return 1
}

if [ -n "$HOLDERS" ]; then
	echo
	stop_holders || exit 1
fi

# --- eject --------------------------------------------------------------------

echo
if out=$(diskutil eject "$DISK" 2>&1); then
	echo "$out"
	exit 0
fi
echo "$out"

# macOS names the process that refused, even one lsof could not see.
for pid in $(printf '%s\n' "$out" | sed -n -E 's/.*dissented by PID ([0-9]+).*/\1/p' | sort -u); do
	echo "macOS says this process refused:"
	report_pid "$pid" "${FIRST_MOUNT:-the disk}"
done

if [ "$FORCE" = 1 ]; then
	echo "Forcing the unmount."
	diskutil unmountDisk force "$DISK" && diskutil eject "$DISK" && exit 0
	drutil eject 2>/dev/null && exit 0
	exit 1
fi

echo
echo "Still busy. Options:"
[ "$KILL" = 0 ] && echo "  $0 --kill $TARGET     stop the programs above, then eject"
echo "  $0 --force $TARGET    also force the unmount (fine for a read-only disc)"
echo "  sudo lsof +f -- \"${FIRST_MOUNT:-/Volumes/NAME}\"   see programs run by root"
exit 1
