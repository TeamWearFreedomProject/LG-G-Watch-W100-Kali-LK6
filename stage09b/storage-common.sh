#!/bin/sh
# Shared fail-closed checks for Stage09B, sourced by scripts in /tmp.
B=/bin/busybox
D=/sys/block/mmcblk0
P=/sys/class/block/mmcblk0p21
DEV=/dev/mmcblk0p21
R=/run/dory-kali
die(){ echo "STAGE09B=FAIL: $*" >&2; exit 1; }
check_geometry(){
    [ "$("$B" uname -r)" = 6.18.0 ] || die "wrong kernel"
    [ "$(cat "$D/size")" = 7634944 ] || die "disk size"
    [ "$(cat "$D/queue/logical_block_size")" = 512 ] || die "sector size"
    [ "$(cat "$P/start")" = 1268736 ] || die "userdata start"
    [ "$(cat "$P/size")" = 6365184 ] || die "userdata size"
    "$B" grep -Fx 'PARTNAME=userdata' "$P/uevent" >/dev/null || die "partition name"
    [ -b "$DEV" ] || die "userdata node absent"
    [ "$(cat "$P/dev")" = 179:21 ] || die "unexpected device number"
    [ "$(cat "$D/ro")" = 1 ] || die "disk must start read-only"
    [ -f /run/stage04.keep ] || die "disable RAM boot watchdog first"
    dmesg | "$B" grep -F 'Stage09A: userdata write fence [1268736,7633920), default read-only' >/dev/null || die "Stage09A fence absent"
    "$B" awk '$3 ~ /^179:/ {found=1} END {exit found?1:0}' /proc/self/mountinfo || die "eMMC already mounted"
    for a in /sys/block/mmcblk0boot*/ro; do
        [ -r "$a" ] && [ "$(cat "$a")" = 1 ] || die "boot area not RO"
    done
}
unlock(){
    echo 0 > "$D/force_ro" || die "force_ro"
    [ "$(cat "$D/ro")" = 0 ] && [ "$(cat "$P/ro")" = 0 ] || die "userdata not RW"
}
relock(){
    echo 1 > "$D/force_ro" || return 1
    [ "$(cat "$D/ro")" = 1 ]
}
