#!/bin/sh
set -eu
B=/bin/busybox
P=/sys/bus/platform/devices
I="$P/fd928000.iommu"
die(){ echo "STAGE08D2B=FAIL: $*" >&2; exit 1; }
[ "$(cat /sys/block/mmcblk0/ro)" = 1 ] || die "eMMC is not read-only"
[ ! -e /run/stage08d2b-attempted ] || die "already attempted; reboot before retry"
"$B" touch /run/stage08d2b-attempted
# Prior-stage probe handles the verified MDSS retry and MDP revision.
"$B" sh /tmp/dory-display-base.sh || die "08D2A prerequisites"
[ -L "$I/driver" ] || die "display IOMMU not bound"
echo "BEFORE=$(cat "$I/power/runtime_status")"
[ "$(cat "$I/power/runtime_status")" != error ] || die "runtime PM error before test; collect dmesg"
# Revert to auto on exit; no repeated resume attempts.
trap 'echo auto > "$I/power/control" 2>/dev/null || :' EXIT
echo on > "$I/power/control" || die "runtime resume failed"
"$B" sleep 1
status=$(cat "$I/power/runtime_status")
echo "RESUME_STATUS=$status"
[ "$status" = active ] || die "not active"
dmesg | "$B" grep -F 'Stage08D2B: display SCM restore success, context 0' >/dev/null || die "SCM success not logged"
echo auto > "$I/power/control" || die "auto PM failed"
i=0
while [ "$(cat "$I/power/runtime_status")" != suspended ] && [ "$i" -lt 10 ]; do
    "$B" sleep 1; i=$((i+1))
done
status=$(cat "$I/power/runtime_status")
echo "SUSPEND_STATUS=$status"
[ "$status" = suspended ] || die "not suspended"
dmesg | "$B" grep -F 'Stage08D2B: display runtime suspend success' >/dev/null || die "suspend success not logged"
dmesg | "$B" grep -Ei 'Stage08D[12]|SCM|iommu.*fault|iommu.*error' | "$B" grep -v 'Kernel command line:' || :
cat /sys/kernel/debug/pm_genpd/pm_genpd_summary
echo "STAGE08D2B=PASS"
