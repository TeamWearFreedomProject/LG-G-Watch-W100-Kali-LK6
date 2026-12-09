#!/bin/sh
# RAM-only monitor, independent of ADB. Default ceiling 300 MHz.
# No workload, no GPU init, no filesystem writes, no voltage changes.
B=/bin/busybox
export PATH=/bin:/usr/bin:/sbin:/usr/sbin
log(){ printf '%s\n' "Stage09C: $*" > /dev/kmsg; }
stop(){
    log "POWER_OFF $*"
    printf '%s\n' "POWER_OFF $*" > /run/stage09c-state
    "$B" poweroff -f
    # Do not restart this hot device if poweroff returns.
    while :; do "$B" sleep 10; done
}
cap(){
    n=0
    for p in /sys/devices/system/cpu/cpufreq/policy*; do
        [ -d "$p" ] || continue
        n=$((n+1))
        [ "$("$B" cat "$p/cpuinfo_min_freq")" = 300000 ] || return 1
        [ "$("$B" cat "$p/cpuinfo_max_freq")" = 787200 ] || return 1
        printf '%s\n' 300000 > "$p/scaling_min_freq" || return 1
        printf '%s\n' "$1" > "$p/scaling_max_freq" || return 1
        v=$("$B" cat "$p/scaling_max_freq") || return 1
        case "$v" in ''|*[!0-9]*) return 1;; esac
        [ "$v" -le "$1" ] || return 1
    done
    [ "$n" -gt 0 ]
}
sample(){
    max=-40000
    n=0
    seen=" "
    for z in /sys/class/thermal/thermal_zone*; do
        [ -r "$z/type" ] || continue
        t=$("$B" cat "$z/type") || continue
        case "$t" in cpu0-thermal|cpu1-thermal|dory-tsens0|dory-tsens1|dory-tsens3|dory-tsens4) ;; *) continue;; esac
        case "$seen" in *" $t "*) return 1;; esac
        seen="$seen$t "
        v=$("$B" cat "$z/temp") || return 1
        case "$v" in -[0-9]*|[0-9]*) ;; *) return 1;; esac
        [ "$v" -ge -20000 ] 2>/dev/null && [ "$v" -le 150000 ] 2>/dev/null || return 1
        [ "$v" -lt 60000 ] || stop "$t=$v"
        [ "$v" -le "$max" ] || max=$v
        n=$((n+1))
    done
    [ "$n" = 6 ]
}
good=0
bad=0
last=0
lastmode=
# Kernel default powersave applies before the first policy is available.
# A missing/unreliable sensor or policy never permits a higher clock.
while :; do
    if sample && cap 300000; then
        good=$((good+1))
        bad=0
        target=300000
        mode=SAFE
        if [ "$good" -ge 3 ] && [ -f /run/stage09c.dynamic ]; then
            mode=DYNAMIC
            # 2C hysteresis before increasing ceiling; no rise at high temperature.
            if [ "$max" -ge 55000 ]; then target=300000
            elif [ "$max" -ge 50000 ]; then target=384000
            elif [ "$max" -ge 45000 ]; then target=600000
            else target=787200
            fi
            if [ "$last" -gt 0 ] && [ "$target" -gt "$last" ]; then
                case "$last" in
                    300000) [ "$max" -lt 53000 ] || target=$last;;
                    384000) [ "$max" -lt 48000 ] || target=$last;;
                    600000) [ "$max" -lt 43000 ] || target=$last;;
                esac
            fi
            for p in /sys/devices/system/cpu/cpufreq/policy*; do
                printf '%s\n' schedutil > "$p/scaling_governor" || stop "governor failure"
            done
            cap "$target" || stop "CPU cap failure"
        else
            for p in /sys/devices/system/cpu/cpufreq/policy*; do
                printf '%s\n' powersave > "$p/scaling_governor" || stop "powersave failure"
            done
        fi
        printf 'MODE=%s\nSENSORS=%s\nMAX_TEMP_MC=%s\nCPU_CAP_KHZ=%s\nVALID_SAMPLES=%s\n' "$mode" "$n" "$max" "$target" "$good" > /run/stage09c-state
        if [ "$last" != "$target" ] || [ "$lastmode" != "$mode" ]; then log "$mode max=$max cap=$target"; fi
        last=$target
        lastmode=$mode
    else
        good=0
        bad=$((bad+1))
        "$B" rm -f /run/stage09c.dynamic
        cap 300000 || :
        printf 'MODE=WAIT_SENSOR_OR_CPUFREQ\nBAD_SAMPLES=%s\n' "$bad" > /run/stage09c-state
        # Short bounded grace for deferred driver probing. No indefinite hot idle.
        [ "$bad" -lt 20 ] || stop "thermal sensors or cpufreq unavailable"
    fi
    "$B" sleep 2
done
