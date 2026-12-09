#!/bin/sh
# Destructive install. Only the explicitly confirmed userdata partition.
set -eu
set -o pipefail
. /tmp/dory-storage-common.sh
[ "$#" = 1 ] && [ "$1" = ERASE-USERDATA ] || die "explicit ERASE-USERDATA argument required"
check_geometry
A=/tmp/dory-kali-userdata.ext4.gz
C=/tmp/dory-kali-userdata.sha256
[ -f "$A" ] && [ -f "$C" ] || die "missing image or manifest"
for a in sha256sum gzip dd awk wc sync; do
    "$B" --list | "$B" grep -Fx "$a" >/dev/null || die "missing applet $a"
done
read -r gz raw bytes extra < "$C"
[ "$bytes" = 3258974208 ] && [ -z "${extra:-}" ] || die "image size manifest"
[ "${#gz}" = 64 ] && [ "${#raw}" = 64 ] || die "digest lengths"
case "$gz$raw" in *[!0-9a-f]*) die "invalid digests";; esac
[ "$("$B" wc -c < "$A")" -le 201326592 ] || die "compressed image exceeds 192 MiB"
avail=$("$B" awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
[ "$avail" -ge 131072 ] || die "less than 128 MiB free RAM"
actual=$("$B" sha256sum "$A")
[ "${actual%% *}" = "$gz" ] || die "compressed SHA256 mismatch"
[ ! -e /run/stage09b-install-attempted ] || die "already attempted this boot; reboot before retry"
"$B" touch /run/stage09b-install-attempted
cleanup(){
    "$B" sync || :
    relock || echo "WARNING: relock failed; reboot before further operations" >&2
}
trap cleanup EXIT
echo "Erasing ONLY userdata: $DEV (3108 MiB)"
unlock
# The kernel fence rejects writes outside the fixed physical range.
# Pipefail catches decompression and write errors.
"$B" gzip -dc "$A" | "$B" dd of="$DEV" bs=1048576
"$B" sync
relock || die "relock failed"
echo "WRITE_COMPLETE=PASS"
echo "Checking full partition SHA256 (read-only)..."
actual=$("$B" sha256sum "$DEV")
[ "${actual%% *}" = "$raw" ] || die "raw readback SHA256 mismatch"
echo "RAW_SHA256=$raw"
echo "STAGE09B_IMAGE=PASS"
echo "FINAL_RO=$(cat "$D/ro")"
"$B" rm "$A"
trap - EXIT
