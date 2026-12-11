#!/bin/sh
# 09C3D: bounded, read-only persistence and userspace check. No repair, network or writes.
set -eu
B=/bin/busybox
D=/sys/block/mmcblk0
P=/sys/class/block/mmcblk0p21
DEV=/dev/mmcblk0p21
R=/run/dory-kali
S=/run/stage09c-state
mounted=0
created=0
die(){ printf '%s\n' "STAGE09C3D=FAIL: $*" >&2; exit 1; }
readf(){ "$B" cat "$1"; }
cleanup(){
    if [ "$mounted" = 1 ]; then
        "$B" umount "$R" || { echo UNMOUNT_FAILED >&2; return 1; }
        mounted=0
    fi
    if [ "$created" = 1 ]; then
        "$B" rmdir "$R" || return 1
        created=0
    fi
    [ "$(readf "$D/ro")" = 1 ] && [ "$(readf "$P/ro")" = 1 ]
}
trap 'cleanup || echo CLEANUP_FAILED >&2' EXIT
check_safe(){
    "$B" grep -Fx MODE=SAFE "$S" >/dev/null || die "thermal monitor not SAFE"
    "$B" grep -Fx SENSORS=6 "$S" >/dev/null || die "missing sensor"
    "$B" grep -Fx CPU_CAP_KHZ=300000 "$S" >/dev/null || die "CPU cap"
    temp=$("$B" sed -n 's/^MAX_TEMP_MC=//p' "$S")
    case "$temp" in ''|*[!0-9]*) die "invalid temperature";; esac
    [ "$temp" -lt 45000 ] || die "temperature too high for verification"
    read -r u rest < /proc/uptime
    [ "${u%%.*}" -lt 60 ] || die "insufficient time before shutdown; no mount attempted"
    [ ! -e /run/stage09c.dynamic ] || die "dynamic control enabled"
    [ ! -e /run/stage09c3c-event ] || die "shutdown pending"
}
check_safe
[ "$("$B" uname -r)" = 6.18.0 ] || die "wrong kernel"
[ "$(readf "$D/size")" = 7634944 ] || die "disk geometry"
[ "$(readf "$D/queue/logical_block_size")" = 512 ] || die "sector size"
[ "$(readf "$P/start")" = 1268736 ] || die "partition start"
[ "$(readf "$P/size")" = 6365184 ] || die "partition size"
[ "$(readf "$P/dev")" = 179:21 ] || die "partition device"
"$B" grep -Fx PARTNAME=userdata "$P/uevent" >/dev/null || die "partition name"
[ -b "$DEV" ] || die "missing block device"
[ "$(readf "$D/ro")" = 1 ] && [ "$(readf "$P/ro")" = 1 ] || die "not read-only"
for a in /sys/block/mmcblk0boot*/ro; do
    [ -r "$a" ] && [ "$(readf "$a")" = 1 ] || die "boot area not RO"
done
"$B" dmesg | "$B" grep -F 'Stage09A: userdata write fence [1268736,7633920), default read-only' >/dev/null || die "write fence absent"
"$B" awk '$3 ~ /^179:/ {found=1} END {exit found?1:0}' /proc/self/mountinfo || die "eMMC already mounted"
[ ! -e "$R" ] || die "mount directory exists"
"$B" mkdir "$R"
created=1
"$B" mount -t ext4 -o ro,noload,nodev,nosuid "$DEV" "$R" || die "RO mount failed; do not repair"
mounted=1
"$B" awk -v r="$R" '$3=="179:21" && $5==r && $6 ~ /^ro(,|$)/ {ok=1} END {exit !ok}' /proc/self/mountinfo || die "mount verification"
echo RO_MOUNT=PASS
# Only inspect known marker and run small, non-networked commands.
marker=$("$B" timeout 5 "$B" chroot "$R" /bin/cat /var/lib/dory/stage09b-marker) || die "marker read"
[ "$marker" = DORY-STAGE09B-PERSISTENT ] || die "marker mismatch"
echo "MARKER=$marker"
echo STAGE09B_PERSISTENCE=PASS
"$B" timeout 5 "$B" chroot "$R" /bin/cat /etc/os-release || die "os-release"
arch=$("$B" timeout 5 "$B" chroot "$R" /usr/bin/dpkg --print-architecture) || die "dpkg"
[ "$arch" = armhf ] || die "architecture"
echo "ARCH=$arch"
"$B" timeout 5 "$B" chroot "$R" /usr/bin/apt --version || die "apt"
"$B" df -h "$R"
check_safe
cleanup || die "cleanup"
trap - EXIT
echo FINAL_RO=1
echo STAGE09C3D=PASS
