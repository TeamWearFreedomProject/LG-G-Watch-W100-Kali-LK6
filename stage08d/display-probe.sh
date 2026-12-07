#!/bin/sh
set -eu
B=/bin/busybox
P=/sys/bus/platform/devices
M="$P/fd900000.display-subsystem"
die(){ echo "STAGE08D=FAIL: $*" >&2; exit 1; }
[ "$(cat /sys/block/mmcblk0/ro)" = 1 ] || die "eMMC not read-only"
"$B" mount -t debugfs debugfs /sys/kernel/debug 2>/dev/null || :
[ -L "$P/fd8c0000.clock-controller/driver" ] || die "MMCC not ready"
if [ ! -L "$M/driver" ]; then
    [ ! -e /run/stage08d-mdss-retry ] || die "MDSS already retried"
    "$B" touch /run/stage08d-mdss-retry
    echo MDSS_RETRY=once
    echo fd900000.display-subsystem > /sys/bus/platform/drivers/msm-mdss/bind || die "MDSS bind failed"
fi
"$B" sleep 2
"$B" ls -l /dev/dri /sys/class/drm /sys/class/backlight
cat /sys/kernel/debug/pm_genpd/pm_genpd_summary
dmesg | "$B" grep -Ei 'Stage08D|mdss|mdp5|dsi|lm3530|nt35310|iommu|fault|timeout' | "$B" grep -v 'Kernel command line:' || :
/tmp/dory-kms || die "KMS resources unavailable"
echo STAGE08D_RESOURCES=PASS
