#!/bin/sh
# Observe existing kernel state; no writes, mounts, DRM opens, charger or clock changes.
B=/bin/busybox
echo '=== thermal state ==='
"$B" cat /run/stage09c-state
echo '=== MAX17050 passive snapshot ==='
found=0
for p in /sys/bus/i2c/drivers/dory-max17050-readonly/*/snapshot; do
    [ -r "$p" ] || continue
    found=1
    echo "$p"
    "$B" timeout 5 "$B" cat "$p" || echo GAUGE_READ_FAILED
done
[ "$found" = 1 ] || echo GAUGE_NOT_BOUND
echo '=== I2C adapters and deferred probes ==='
"$B" ls -l /sys/class/i2c-adapter
[ ! -r /sys/kernel/debug/devices_deferred ] || "$B" cat /sys/kernel/debug/devices_deferred
echo '=== USB / adbd ==='
"$B" cat /run/stage04-state
"$B" tail -n 25 /run/adbd.log
echo '=== power domains ==='
[ ! -r /sys/kernel/debug/pm_genpd/pm_genpd_summary ] || "$B" cat /sys/kernel/debug/pm_genpd/pm_genpd_summary
echo '=== CPU idle availability ==='
"$B" ls -l /sys/devices/system/cpu/cpu0/cpuidle /sys/devices/system/cpu/cpuidle 2>/dev/null || :
echo '=== RPM / GPU / USB / gauge messages ==='
"$B" dmesg | "$B" grep -Ei 'Stage09C3E1|USBIN|extcon|i2c|rpm.*(error|fail)|ocmem|adreno|supply.*dummy|watchdog|PS_HOLD' | "$B" tail -n 70
echo '=== storage read-only ==='
"$B" cat /sys/block/mmcblk0/ro /sys/class/block/mmcblk0p21/ro
echo 'GAUGE_READ_IS_NOT_BATTERY_SAFETY_CERTIFICATION'
