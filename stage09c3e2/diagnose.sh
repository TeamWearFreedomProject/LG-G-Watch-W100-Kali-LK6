#!/bin/sh
# Observe existing kernel state; no writes, mounts, DRM opens, charger or clock changes.
B=/bin/busybox
echo '=== thermal state ==='
"$B" cat /run/stage09c-state
echo '=== USBIN raw and published state ==='
for p in /sys/bus/platform/drivers/dory-usbin-monitor/*/audit; do
    [ -r "$p" ] || continue
    "$B" cat "$p"
done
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
"$B" dmesg | "$B" grep -Ei 'Stage09C3E2|USBIN|extcon|i2c|rpm.*(error|fail)|ocmem|adreno|supply.*dummy|watchdog|PS_HOLD' | "$B" tail -n 70
echo '=== storage read-only ==='
"$B" cat /sys/block/mmcblk0/ro /sys/class/block/mmcblk0p21/ro
echo 'USB_RECOVERY_NOT_YET_HARDWARE_VERIFIED'
