#!/bin/sh
# RAM-only SquashFS. Never mount eMMC.
set -eu
B=/bin/busybox
R=/run/stage08d-root
F=/tmp/stage08d-frame
A=/tmp/stage08c-kali-gfx.squashfs
C=/tmp/stage08c-kali-gfx.sha256
die(){ echo "STAGE08D_GPU=FAIL: $*" >&2; exit 1; }
[ -f /run/stage08b.pass ] || die "08B must pass in this boot"
[ "$(cat /run/stage08b.pass)" = STAGE08B=PASS ] || die "invalid 08B marker"
[ "$(cat /sys/block/mmcblk0/ro)" = 1 ] || die "eMMC not read-only"
[ -f "$A" ] && [ -f "$C" ] || die "missing image or checksum"
read -r expected filename extra < "$C"
[ "$filename" = stage08c-kali-gfx.squashfs ] && [ -z "${extra:-}" ] || die "bad checksum file"
actual=$("$B" sha256sum "$A")
[ "${actual%% *}" = "$expected" ] || die "checksum mismatch"
[ "$("$B" wc -c < "$A")" -le 125829120 ] || die "compressed image too large"
available=$("$B" awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
[ "$available" -ge 204800 ] || die "less than 200 MiB available"
[ ! -e "$R" ] || die "reboot before retry"
[ -x /tmp/dory-egl-frame ] || die "missing frame executable"
[ ! -e "$F" ] || die "reboot before retry"
"$B" mkdir "$R" "$F"
"$B" cp /tmp/dory-egl-frame "$F/dory-egl-frame"
cleanup(){
    "$B" umount "$R/tmp" 2>/dev/null || :
    "$B" umount "$R/sys" 2>/dev/null || :
    "$B" umount "$R/proc" 2>/dev/null || :
    "$B" umount "$R/dev" 2>/dev/null || :
    "$B" umount "$R" 2>/dev/null || :
}
trap cleanup EXIT
"$B" mount -t squashfs -o loop,ro "$A" "$R"
"$B" mount --bind /dev "$R/dev"
"$B" mount -t proc proc "$R/proc"
"$B" mount --bind /sys "$R/sys"
"$B" mount --bind "$F" "$R/tmp"
"$B" chroot "$R" /usr/bin/env -u LD_PRELOAD -u LIBGL_ALWAYS_SOFTWARE -u GALLIUM_DRIVER -u MESA_LOADER_DRIVER_OVERRIDE MESA_SHADER_CACHE_DISABLE=true XDG_CACHE_HOME=/tmp /tmp/dory-egl-frame
[ "$("$B" wc -c < "$F/dory-frame.raw")" = 313600 ] || die "invalid frame size"
echo "GPU frame ready at $F/dory-frame.raw; display separately with dory-kms show."
