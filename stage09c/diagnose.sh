#!/bin/sh
B=/bin/busybox
echo '=== Stage09C monitor ==='
"$B" cat /run/stage09c-state
echo '=== Thermal ==='
for z in /sys/class/thermal/thermal_zone*; do
    [ -r "$z/type" ] || continue
    printf '%s ' "$("$B" cat "$z/type")"
    "$B" cat "$z/temp"
done
echo '=== CPU policies ==='
for p in /sys/devices/system/cpu/cpufreq/policy*; do
    [ -d "$p" ] || continue
    echo "$p"
    for f in scaling_available_frequencies scaling_cur_freq scaling_min_freq scaling_max_freq scaling_governor; do
        printf '%s=' "$f"; "$B" cat "$p/$f"
    done
done
echo '=== GPU runtime PM (no DRM open) ==='
for p in /sys/bus/platform/devices/*gpu*/power/runtime_status; do
    [ -r "$p" ] || continue
    printf '%s=' "$p"; "$B" cat "$p"
done
echo '=== Cooling devices ==='
for p in /sys/class/thermal/cooling_device*; do
    [ -r "$p/type" ] || continue
    printf '%s ' "$("$B" cat "$p/type")"
    "$B" cat "$p/cur_state"
done
echo '=== USB ==='
"$B" cat /run/stage04-state
echo '=== Read-only eMMC ==='
"$B" cat /sys/block/mmcblk0/ro
echo '=== Kernel log ==='
dmesg | "$B" grep -Ei 'stage09c|tsens|thermal|cpufreq|cooling|usb.*(error|timeout)|adreno' | "$B" tail -n 80
