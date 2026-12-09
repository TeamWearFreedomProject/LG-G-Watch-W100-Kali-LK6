#!/bin/sh
# Prove a normal ext4 file survives power cycle. No formatting here.
set -eu
. /tmp/dory-storage-common.sh
[ "$#" = 1 ] || die "use write-marker or verify"
mode=$1
case "$mode" in write-marker|verify) ;; *) die "invalid mode";; esac
check_geometry
[ ! -e "$R" ] || die "mount directory already exists"
"$B" mkdir "$R"
mounted=0
cleanup(){
    if [ "$mounted" = 1 ]; then
        "$B" sync || :
        "$B" umount "$R" || { echo "WARNING: unmount failed; stop and reboot" >&2; return 1; }
    fi
    relock || return 1
    "$B" rmdir "$R" || :
}
trap cleanup EXIT
if [ "$mode" = write-marker ]; then
    # Read-only validation before any writable mount.
    "$B" mount -t ext4 -o ro,noload "$DEV" "$R"
    mounted=1
    "$B" grep -Fx 'ID=kali' "$R/etc/os-release" || die "not Kali"
    "$B" umount "$R"
    mounted=0
    unlock
    "$B" mount -t ext4 -o rw,nodiscard "$DEV" "$R"
else
    "$B" mount -t ext4 -o ro,noload "$DEV" "$R"
fi
mounted=1
"$B" cat "$R/etc/os-release"
arch=$("$B" chroot "$R" /usr/bin/dpkg --print-architecture)
[ "$arch" = armhf ] || die "not armhf"
echo "ARCH=$arch"
"$B" df -h "$R"
if [ "$mode" = write-marker ]; then
    "$B" mkdir -p "$R/var/lib/dory"
    printf '%s\n' 'DORY-STAGE09B-PERSISTENT' > "$R/var/lib/dory/stage09b-marker"
    "$B" sync
else
    [ -f "$R/var/lib/dory/stage09b-marker" ] || die "marker missing"
    [ "$("$B" cat "$R/var/lib/dory/stage09b-marker")" = DORY-STAGE09B-PERSISTENT ] || die "marker mismatch"
fi
cleanup || die "cleanup failed"
trap - EXIT
echo "FINAL_RO=$(cat "$D/ro")"
if [ "$mode" = write-marker ]; then
    echo "STAGE09B_MARKER_WRITTEN=PASS"
else
    echo "STAGE09B_PERSISTENCE=PASS"
fi
