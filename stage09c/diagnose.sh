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
echo '=== CPU clock providers ==='
for p in /sys/bus/platform/devices/*f9016000* /sys/bus/platform/devices/*f9011000* /sys/bus/platform/devices/qcom-apcs-msm8916-clk* /sys/bus/platform/devices/cpufreq-dt*; do
    [ -d "$p" ] || continue
    printf '%s driver=' "${p##*/}"
    if [ -L "$p/driver" ]; then "$B" readlink "$p/driver"; else echo UNBOUND; fi
done
"$B" mount -t debugfs debugfs /sys/kernel/debug 2>/dev/null || :
if [ -r /sys/kernel/debug/devices_deferred ]; then
    echo '=== Deferred devices ==='
    "$B" cat /sys/kernel/debug/devices_deferred
fi
if [ -r /sys/kernel/debug/clk/clk_summary ]; then
    echo '=== Relevant clock rates ==='
    "$B" grep -E 'a53pll|a53mux|gpll0_vote|xo_board' /sys/kernel/debug/clk/clk_summary || :
fi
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
dmesg | "$B" grep -Ei 'stage09c|tsens|thermal|cpufreq|cooling|usb.*(error|timeout)|adreno|apcs|a53pll|f9016000|f9011000|opp:' | "$B" tail -n 80
