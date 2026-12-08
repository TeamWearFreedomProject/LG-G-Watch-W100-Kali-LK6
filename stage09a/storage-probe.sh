#!/bin/sh
# No data writes, no mounts, no format. Only temporarily toggle disk RO.
set -eu
B=/bin/busybox
D=/sys/block/mmcblk0
P=/sys/class/block/mmcblk0p21
die(){ echo "STAGE09A=FAIL: $*" >&2; exit 1; }
[ "$(cat "$D/size")" = 7634944 ] || die "disk size"
[ "$(cat "$D/queue/logical_block_size")" = 512 ] || die "logical sector size"
[ "$(cat "$P/start")" = 1268736 ] || die "userdata start"
[ "$(cat "$P/size")" = 6365184 ] || die "userdata size"
"$B" grep -Fx 'PARTNAME=userdata' "$P/uevent" >/dev/null || die "partition name"
"$B" grep -E 'mmcblk0' /proc/mounts && die "eMMC already mounted"
[ "$(cat "$D/ro")" = 1 ] || die "not default read-only"
dmesg | "$B" grep -F 'Stage09A: userdata write fence' || die "kernel fence log missing"
echo "GEOMETRY=PASS"
echo "INITIAL_RO=$(cat "$D/ro")"
# Change only in-memory kernel disk policy; never write a sector.
trap 'echo 1 > "$D/force_ro" || echo "WARNING: relock failed; reboot"' EXIT
echo 0 > "$D/force_ro" || die "force_ro toggle"
[ "$(cat "$D/ro")" = 0 ] || die "candidate stayed read-only"
echo "TEMPORARY_RO=$(cat "$D/ro")"
echo 1 > "$D/force_ro"
[ "$(cat "$D/ro")" = 1 ] || die "relock failed"
trap - EXIT
echo "FINAL_RO=$(cat "$D/ro")"
for a in /sys/block/mmcblk0boot*/ro; do
    [ -r "$a" ] || die "boot partition status unavailable"
    [ "$(cat "$a")" = 1 ] || die "boot area writable"
done
echo "STAGE09A_POLICY=PASS"
echo "No sectors written. Actual write/readback remains untested."
