#!/system/bin/sh
# EV screen capture, read-only.
# Watches which app is on screen for about 2 minutes while the driver opens the
# Electric Vehicle screen, then copies the app files (apk + odex) of every app
# that was on screen, so the screen's pictures can be found on a PC.
# Nothing is installed, /system is never remounted, no vehicle command is sent,
# no system log is saved. NEMESIS runs this as root with cwd = USB root.
# KitKat toolbox only: no grep/awk/sed; lines are matched with case.
export PATH=/sbin:/vendor/bin:/system/sbin:/system/bin:/system/xbin
export LD_LIBRARY_PATH=/vendor/lib:/system/lib
set -f

ROUNDS=40          # one look at the screen per round
STEP=2             # seconds between rounds

USBROOT=${0%/*}
case "$USBROOT" in /*) ;; *) USBROOT=$(pwd) ;; esac
# Only ever write to the stick. Never fall back to internal storage.
case "$USBROOT" in
    /storage/usb*|/mnt/media_rw/usb*) ;;
    *) echo "refusing: script is not running from a USB volume ($USBROOT)"; exit 1 ;;
esac

STAMP=$(date '+%Y%m%d-%H%M%S')
OUT=$USBROOT/ev-screen-capture-$STAMP
LOG=$OUT/capture.log
mkdir -p "$OUT/apps" || exit 1
[ -d "$OUT/apps" ] || exit 1

say() {
    LINE="$(date '+%Y-%m-%d %H:%M:%S') $*"
    echo "$LINE"
    echo "$LINE" >> "$LOG"
}

# copy_file SRC DST : byte copy with cat, verified with cmp (toolbox cmp has no -s).
copy_file() {
    if [ ! -f "$1" ]; then say "skip: $1 not present"; return 0; fi
    if cat "$1" > "$2" 2>/dev/null && cmp "$1" "$2" >/dev/null 2>&1; then
        md5 "$2" >> "$OUT/md5sums.txt" 2>/dev/null
        say "copied $1"
        COPIED=$((COPIED + 1))
        return 0
    fi
    say "FAIL: copy of $1 did not verify"
    FAILED=1
    return 1
}

# fg_lines: only the lines that name the app on screen (no intents, no extras).
fg_lines() {
    dumpsys activity activities 2>/dev/null | while read -r L; do
        case "$L" in *mResumedActivity*|*mFocusedActivity*) echo "$L" ;; esac
    done
    dumpsys window windows 2>/dev/null | while read -r L; do
        case "$L" in *mCurrentFocus*|*mFocusedApp*) echo "$L" ;; esac
    done
}

# pkg_of LINE: package name from the first word shaped like package/Activity.
pkg_of() {
    for W in $1; do
        case "$W" in
            */*)
                W=${W%%/*}; W=${W##*\{}
                case "$W" in ''|*[!A-Za-z0-9._]*) return 1 ;; esac
                echo "$W"; return 0 ;;
        esac
    done
    return 1
}

FAILED=0
COPIED=0
SEEN=" "
say "==== ev-screen-capture start (USB root $USBROOT)"
{
    echo "# ev-screen-capture report $STAMP"
    echo "software=$(getprop ro.build.product)"
    echo "sdk=$(getprop ro.build.version.sdk)"
    echo "incremental=$(getprop ro.build.version.incremental)"
    echo
    echo "[/system/app]"
    ls -l /system/app 2>&1
    echo
    echo "[/system/priv-app]"
    ls -l /system/priv-app 2>&1
} > "$OUT/report.txt" 2>&1
say "wrote report.txt"

say "watching the screen: open the Electric Vehicle screen now and stay on it"
LAST=""
R=0
while [ $R -lt $ROUNDS ]; do
    fg_lines > "$OUT/fg-now.txt"
    NOW=""
    while read -r L; do
        P=$(pkg_of "$L") || continue
        case "$SEEN" in *" $P "*) ;; *) SEEN="$SEEN$P " ;; esac
        [ -z "$NOW" ] && NOW=$P
    done < "$OUT/fg-now.txt"
    if [ "$NOW" != "$LAST" ]; then
        say "on screen: ${NOW:-unknown}"
        { echo "== $(date '+%H:%M:%S') round $R"; cat "$OUT/fg-now.txt"; } >> "$OUT/foreground.txt"
        LAST=$NOW
    fi
    sleep $STEP
    R=$((R + 1))
done
rm -f "$OUT/fg-now.txt"
say "watch done; last on screen: ${LAST:-unknown}; all seen:$SEEN"

{
    echo
    echo "[pm list packages -f]"
    pm list packages -f 2>&1
} >> "$OUT/report.txt"

for P in $SEEN; do
    pm path "$P" > "$OUT/pm-path.txt" 2>&1
    while read -r L; do
        case "$L" in package:/*) A=${L#package:} ;; *) continue ;; esac
        echo "$P $A" >> "$OUT/apps/paths.txt"
        copy_file "$A" "$OUT/apps/${A##*/}"
        case "$A" in *.apk) O=${A%.apk}.odex; copy_file "$O" "$OUT/apps/${O##*/}" ;; esac
    done < "$OUT/pm-path.txt"
done
rm -f "$OUT/pm-path.txt"
say "app files copied ($COPIED files)"

sync 2>/dev/null
if [ "$FAILED" = 0 ] && [ "$COPIED" -gt 0 ]; then
    say "DONE -> $OUT  (remove the USB drive now)"
    exit 0
fi
say "FINISHED WITH ERRORS -> $OUT  (keep everything; remove the USB drive)"
exit 1
