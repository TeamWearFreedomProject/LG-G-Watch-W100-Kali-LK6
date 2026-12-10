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
echo '=== GPU clocks / regulator / devfreq (read-only; no DRM open) ==='
if [ -r /sys/kernel/debug/clk/clk_summary ]; then
    "$B" grep -Ei 'gfx3d|gpu|oxili|ocmem|gmem' /sys/kernel/debug/clk/clk_summary || :
fi
if [ -r /sys/kernel/debug/regulator/regulator_summary ]; then
    "$B" grep -Ei 'gpu|vddcx|vdd|ocmem|s[1-9][[:space:]]' /sys/kernel/debug/regulator/regulator_summary | "$B" head -n 35 || :
fi
for p in /sys/bus/platform/devices/*gpu*; do
    [ -d "$p" ] || continue
    for f in power/control power/runtime_status power/runtime_active_time power/runtime_suspended_time power/autosuspend_delay_ms; do
        [ -r "$p/$f" ] || continue
        printf '%s=' "$f"; "$B" cat "$p/$f"
    done
done
for p in /sys/class/devfreq/*; do
    [ -d "$p" ] || continue
    echo "$p"
    for f in name governor cur_freq min_freq max_freq available_frequencies; do
        [ -r "$p/$f" ] || continue
        printf '%s=' "$f"; "$B" cat "$p/$f"
    done
done
echo '=== Uptime / CPU idle ==='
"$B" cat /proc/uptime
for p in /sys/devices/system/cpu/cpu0/cpuidle/state*; do
    [ -d "$p" ] || continue
    printf '%s ' "$("$B" cat "$p/name")"
    "$B" cat "$p/usage" "$p/time"
done
echo '=== Cooling devices ==='
for p in /sys/class/thermal/cooling_device*; do
    [ -r "$p/type" ] || continue
    printf '%s ' "$("$B" cat "$p/type")"
    "$B" cat "$p/cur_state"
done
echo '=== USB ==='
"$B" cat /run/stage04-state
echo '=== USB recovery history (RAM) ==='
"$B" tail -n 25 /run/stage04.log
echo '=== adbd log (RAM) ==='
"$B" tail -n 30 /run/adbd.log
echo '=== Read-only eMMC ==='
"$B" cat /sys/block/mmcblk0/ro
echo '=== Kernel log ==='
dmesg | "$B" grep -Ei 'stage09c|tsens|thermal|cpufreq|cooling|usb.*(error|timeout)|adreno|apcs|a53pll|f9016000|f9011000|opp:' | "$B" tail -n 80

echo '=== Crash diagnostics ==='
"$B" cat /proc/cmdline
for f in /sys/module/qcom_scm/parameters/download_mode /proc/sys/kernel/panic /proc/sys/kernel/panic_on_oops; do
    [ -r "$f" ] || continue
    printf '%s=' "$f"; "$B" cat "$f"
done
# Read sysfs only, never open /dev/watchdog or change its behavior.
for p in /sys/class/watchdog/watchdog*; do
    [ -d "$p" ] || continue
    echo "$p"
    for f in identity state status bootstatus timeout timeleft pretimeout nowayout; do
        [ -r "$p/$f" ] || continue
        printf '%s=' "$f"; "$B" cat "$p/$f"
    done
done
echo '=== Ramoops files from previous boot ==='
"$B" ls -l /sys/fs/pstore
echo '=== Ramoops / SCM / reset kernel log ==='
dmesg | "$B" grep -Ei 'ramoops|pstore|watchdog|Stage09C3B|download mode|qcom_scm|pshold|panic|oops' | "$B" tail -n 80
