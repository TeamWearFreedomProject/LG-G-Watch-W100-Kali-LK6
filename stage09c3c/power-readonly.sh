
echo '=== Stage09C3C shutdown marker ==='
if [ -r /run/stage09c3c-event ]; then "$B" cat /run/stage09c3c-event; else echo SESSION_RUNNING; fi
echo '=== Power supply read-only sysfs ==='
found=0
for p in /sys/class/power_supply/*; do
    [ -d "$p" ] || continue
    found=1
    echo "$p"
    for f in type status present online voltage_now current_now temp capacity health; do
        [ -r "$p/$f" ] || continue
        printf '%s=' "$f"; "$B" cat "$p/$f"
    done
done
[ "$found" = 1 ] || echo NO_POWER_SUPPLY_PROVIDER
echo '=== IIO provider discovery (no raw channel conversions) ==='
for p in /sys/bus/iio/devices/iio:device*; do
    [ -d "$p" ] || continue
    printf '%s ' "$p"; "$B" cat "$p/name"
    "$B" ls "$p" | "$B" grep -E '^in_.*_(raw|input|scale|label)$' || :
done
echo '=== PMIC / reboot reason provider discovery ==='
for p in /sys/bus/nvmem/devices/*; do
    [ -d "$p" ] || continue
    echo "$p"
done
echo 'No direct PMIC register access; reset reason and battery voltage may be unavailable.'
