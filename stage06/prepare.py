#!/usr/bin/env python3
"""Build-time-only changes: expose the onboard eMMC for read-only diagnostics."""
from pathlib import Path
p=Path("linux-6.18/arch/arm/boot/dts/qcom/qcom-apq8026-lg-dory.dts")
s=p.read_text()
# Dory stock source: SDHC1, 8 bits, L17 2.95V, L6 1.8V.
# Conservative clock; leave SDHC3/WLAN and charger unchanged.
s += """
&rpm_requests {
    regulators {
        pm8226_l17: l17 {
            regulator-min-microvolt = <2950000>;
            regulator-max-microvolt = <2950000>;
        };
        pm8226_l6: l6 {
            regulator-min-microvolt = <1800000>;
            regulator-max-microvolt = <1800000>;
        };
    };
};
&sdhc_1 {
    vmmc-supply = <&pm8226_l17>;
    vqmmc-supply = <&pm8226_l6>;
    bus-width = <8>;
    non-removable;
    no-sd;
    no-sdio;
    max-frequency = <25000000>;
    status = "okay";
};
"""
p.write_text(s)
p=Path("linux-6.18/drivers/mmc/core/block.c")
s=p.read_text()
old="md->read_only = mmc_blk_readonly(card);"
assert s.count(old)==1
s=s.replace(old,"md->read_only = 1; /* Dory Stage 06: diagnostic block disks only */")
# Deny raw user MMC commands as well as ordinary writable block opens.
for name in ("mmc_blk_ioctl", "mmc_rpmb_ioctl"):
    start=s.index(name+"(")
    # mmc_rpmb_ioctl has a documentation mention before the definition.
    if name=="mmc_rpmb_ioctl":
        start=s.index("static long mmc_rpmb_ioctl(")
    switch=s.index("\n\tswitch (cmd) {",start)
    s=s[:switch]+"""
	if (cmd == MMC_IOC_CMD || cmd == MMC_IOC_MULTI_CMD)
		return -EROFS;
"""+s[switch:]
p.write_text(s)
print("Stage 06: SDHC1 enabled, MMC block disks default read-only, raw MMC ioctl denied.")
