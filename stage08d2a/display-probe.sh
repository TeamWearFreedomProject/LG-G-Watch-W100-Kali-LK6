#!/bin/sh
set -eu
B=/bin/busybox
P=/sys/bus/platform/devices
M="$P/fd900000.display-subsystem"
die(){ echo "STAGE08D2A=FAIL: $*" >&2; exit 1; }
test "$(cat /sys/block/mmcblk0/ro)" = 1 || die "eMMC not read-only"
"$B" mount -t debugfs debugfs /sys/kernel/debug 2>/dev/null || :
# Wait for the supplier, then retry at most once, without unbinding anything.
i=0
while [ ! -L "$P/fd8c0000.clock-controller/driver" ] && [ "$i" -lt 30 ]; do
    "$B" sleep 1; i=$((i+1))
done
[ -L "$P/fd8c0000.clock-controller/driver" ] || die "MMCC unbound"
if [ ! -L "$M/driver" ]; then
    [ ! -e /run/stage08d2-mdss-retry ] || die "MDSS retry already attempted"
    "$B" touch /run/stage08d2-mdss-retry
    echo "MDSS_RETRY=once"
    echo fd900000.display-subsystem > /sys/bus/platform/drivers/msm-mdss/bind || die "MDSS bind failed"
fi
"$B" sleep 2
failed=0
for name in fd900000.display-subsystem fd922a00.phy fd928000.iommu; do
    echo "DEVICE=$name"
    if [ -L "$P/$name/driver" ]; then "$B" ls -l "$P/$name/driver"; else echo UNBOUND; failed=1; fi
done
echo MDP_AND_CONTEXT
for a in /sys/bus/platform/drivers/dory-mdp5-diag/*/driver /sys/bus/platform/drivers/qcom-iommu-ctx/*/driver; do
    [ -L "$a" ] || continue
    "$B" ls -l "$a"
done
echo IOMMU_PROVIDERS
"$B" ls -l /sys/class/iommu
echo DRM_NODES
"$B" ls -l /dev/dri
echo POWER_DOMAINS
cat /sys/kernel/debug/pm_genpd/pm_genpd_summary
echo LOG
dmesg | "$B" grep -Ei 'Stage08D[12]|mdss|mdp5|dsi|iommu|fault|timeout' | "$B" grep -v 'Kernel command line:' || :
for match in 'Stage08D1: DSI PHY clock provider registered' 'Stage08D2A: display context 0 registered' 'Stage08D2A: display IOMMU registered' 'Stage08D2A: MDP5 version'; do
    dmesg | "$B" grep -F "$match" >/dev/null || failed=1
done
[ "$failed" = 0 ] || die "provider or revision diagnostic missing"
echo "STAGE08D2A=PASS"
