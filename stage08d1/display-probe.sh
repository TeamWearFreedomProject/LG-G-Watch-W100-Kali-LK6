#!/bin/sh
# No register pokes, no panel power, no persistent mounts.
set -eu
B=/bin/busybox
echo STAGE08D1_DISPLAY_PROBE
test "$(cat /sys/block/mmcblk0/ro)" = 1
"$B" mount -t debugfs debugfs /sys/kernel/debug 2>/dev/null || :
for a in /sys/bus/platform/devices/*fd900000* /sys/bus/platform/devices/*fd922a00* /sys/bus/platform/devices/*fd922800*; do
    [ -d "$a" ] || continue
    echo "DEVICE=$a"
    "$B" ls -l "$a/driver" 2>/dev/null || echo UNBOUND
    if [ -r "$a/power/runtime_status" ]; then cat "$a/power/runtime_status"; fi
done
echo DRM_NODES
"$B" ls -l /dev/dri
echo CLOCKS
if [ -r /sys/kernel/debug/clk/clk_summary ]; then
    "$B" grep -Ei 'mdss|dsi0|byte0|pclk0' /sys/kernel/debug/clk/clk_summary || :
fi
echo DEFERRED
if [ -r /sys/kernel/debug/devices_deferred ]; then cat /sys/kernel/debug/devices_deferred; fi
echo LOG
dmesg | "$B" grep -Ei 'Stage08D1|mdss|mdp5|dsi|phy|ocmem|iommu|fault|timeout' || :
echo STAGE08D1_DIAGNOSTIC_COMPLETE
