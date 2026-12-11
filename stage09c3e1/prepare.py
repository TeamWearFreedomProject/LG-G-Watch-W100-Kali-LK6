#!/usr/bin/env python3
"""Enable only the stock-evidenced QUP1 fuel gauge telemetry path."""
from pathlib import Path
import re
stock = Path("stock/arch/arm/boot/dts")
rev = (stock/"apq8026-dory-rev-11.dts").read_text()
base = stock/"apq8026-dory"
rev10=(base/"apq8026-dory-rev-10.dtsi").read_text()
common=(base/"apq8026-dory.dtsi").read_text()
pm=(base/"apq8026-dory-pm.dtsi").read_text()
assert "apq8026-dory-rev-10.dtsi" in rev and "apq8026-dory.dtsi" in rev10
assert "apq8026-dory-pm.dtsi" in common
assert re.search(r'i2c@f9923000\s*\{\s*/\* BLSP-1 QUP-1 \*/',common)
assert re.search(r'qcom,sda-gpio\s*=\s*<&msmgpio 2 0>',common)
assert re.search(r'qcom,scl-gpio\s*=\s*<&msmgpio 3 0>',common)
assert re.search(r'max17050@36\s*\{\s*compatible\s*=\s*"maxim,max17050";\s*reg\s*=\s*<0x36>',pm)
assert 'qcom,vddmax-mv = <4350>;' in pm
p=Path("linux-6.18/arch/arm/boot/dts/qcom/qcom-apq8026-lg-dory.dts")
s=p.read_text()
assert "&blsp1_i2c1 {" not in s
assert '&smbb {\n\tstatus = "disabled";' in s
p.write_text(s+'''
/* Dory REV_11: stock MAX17050, QUP1, GPIO2/3. No charger or gauge configuration. */
&blsp1_i2c1 {
    status = "okay";
    clock-frequency = <100000>;
    fuel-gauge@36 {
        compatible = "lg,dory-max17050-readonly";
        reg = <0x36>;
    };
};
''')
root=Path("linux-6.18/drivers/power/supply")
(root/"dory-max17050-readonly.c").write_bytes(Path("stage09c3e1/gauge.c").read_bytes())
with (root/"Makefile").open("a") as f:
    f.write("\nobj-y += dory-max17050-readonly.o\n")
print("DORY_STOCK_GAUGE_MAPPING=PASS")
