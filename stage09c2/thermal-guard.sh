#!/bin/sh
# 09C2: independent monitor. No GPU open, no eMMC writes.
B=/bin/busybox
export PATH=/bin:/usr/bin:/sbin:/usr/sbin
# First dynamic trial deliberately limited to 384 MHz, with conservative hysteresis.
choose(){
    target=300000
    [ "$1" -lt 45000 ] || return 0
    if [ "$2" = 384000 ] || [ "$1" -lt 42000 ]; then target=384000; fi
}
if [ "${1:-}" = --self-test ]; then
    for case in '41000 300000 384000' '42000 300000 300000' '44000 384000 384000' '45000 384000 300000' '55000 384000 300000' '60000 384000 300000'; do
        set -- $case; choose "$1" "$2"; [ "$target" = "$3" ] || exit 1
    done
    echo THERMAL_POLICY_SELFTEST=PASS; exit 0
fi
log(){ printf '%s\n' "Stage09C2: $*" > /dev/kmsg; }
cap(){
    policies=0
    actual_cap=787200
    for policy in /sys/devices/system/cpu/cpufreq/policy*; do
        [ -d "$policy" ] || continue
        policies=$((policies+1))
        [ "$("$B" cat "$policy/cpuinfo_min_freq")" = 300000 ] || return 1
        [ "$("$B" cat "$policy/cpuinfo_max_freq")" = 787200 ] || return 1
        [ "$("$B" cat "$policy/scaling_min_freq")" = 300000 ] || printf '%s\n' 300000 > "$policy/scaling_min_freq" || return 1
        oldcap=$("$B" cat "$policy/scaling_max_freq") || return 1
        if [ "$oldcap" != "$1" ]; then printf '%s\n' "$1" > "$policy/scaling_max_freq" || return 1; fi
        readcap=$("$B" cat "$policy/scaling_max_freq") || return 1
        case "$readcap" in ''|*[!0-9]*) return 1;; esac
        [ "$readcap" -ge 300000 ] && [ "$readcap" -le "$1" ] || return 1
        [ "$readcap" -ge "$actual_cap" ] || actual_cap=$readcap
        oldgov=$("$B" cat "$policy/scaling_governor") || return 1
        if [ "$oldgov" != "$2" ]; then printf '%s\n' "$2" > "$policy/scaling_governor" || return 1; fi
        [ "$("$B" cat "$policy/scaling_governor")" = "$2" ] || return 1
    done
    [ "$policies" -gt 0 ]
}
state(){
    printf '%s\n' "$@" > /run/stage09c-state.tmp && "$B" mv -f /run/stage09c-state.tmp /run/stage09c-state
}
stop(){
    log "POWER_OFF $*"
    "$B" rm -f /run/stage09c.dynamic
    cap 300000 powersave || :
    state "MODE=POWER_OFF" "REASON=$*"
    "$B" poweroff -f
    while :; do "$B" sleep 10; done
}
sample(){
    max=-40000
    sensors=0
    seen=" "
    for zone in /sys/class/thermal/thermal_zone*; do
        [ -r "$zone/type" ] || continue
        sensor=$("$B" cat "$zone/type") || continue
        case "$sensor" in cpu0-thermal|cpu1-thermal|dory-tsens0|dory-tsens1|dory-tsens3|dory-tsens4) ;; *) continue;; esac
        case "$seen" in *" $sensor "*) return 1;; esac
        seen="$seen$sensor "
        temp=$("$B" cat "$zone/temp") || return 1
        case "$temp" in ''|*[!0-9]*) return 1;; esac
        [ "$temp" -le 150000 ] 2>/dev/null || return 1
        [ "$temp" -lt 60000 ] || stop "$sensor=$temp"
        [ "$temp" -le "$max" ] || max=$temp
        sensors=$((sensors+1))
    done
    [ "$sensors" = 6 ]
}
good=0; bad=0; last=300000; lastmode=; peak=0
while :; do
    if sample; then
        [ "$max" -le "$peak" ] || peak=$max
        target=300000; governor=powersave; mode=SAFE
        # Require 15 consecutive successful samples before explicit opt-in.
        if [ "$good" -ge 15 ] && [ -f /run/stage09c.dynamic ]; then
            choose "$max" "$last"
            mode=DYNAMIC_LIMITED
            [ "$target" = 300000 ] || governor=schedutil
        fi
        if cap "$target" "$governor"; then
            good=$((good+1)); bad=0
            state "MODE=$mode" "SENSORS=$sensors" "MAX_TEMP_MC=$max" "PEAK_TEMP_MC=$peak" "CPU_POLICIES=$policies" "CPU_CAP_KHZ=$actual_cap" "REQUESTED_CAP_KHZ=$target" "VALID_SAMPLES=$good"
            if [ "$last" != "$target" ] || [ "$lastmode" != "$mode" ]; then log "$mode max=$max cap=$actual_cap sensors=$sensors"; fi
            last=$target; lastmode=$mode
        else
            "$B" rm -f /run/stage09c.dynamic
            cap 300000 powersave || :
            good=0; bad=$((bad+1)); last=300000
            state "MODE=WAIT_CPUFREQ" "SENSORS=$sensors" "MAX_TEMP_MC=$max" "BAD_SAMPLES=$bad"
        fi
    else
        "$B" rm -f /run/stage09c.dynamic
        cap 300000 powersave || :
        good=0; bad=$((bad+1)); last=300000
        state "MODE=WAIT_SENSOR" "SENSORS=$sensors" "BAD_SAMPLES=$bad"
    fi
    [ "$bad" -lt 20 ] || stop "thermal sensors or cpufreq unavailable"
    "$B" sleep 2
done
