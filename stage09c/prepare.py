#!/usr/bin/env python3
"""Keep the proven headless GPU and storage path; add conservative thermal trips."""
from pathlib import Path
import re,json
p=Path("linux-6.18/arch/arm/boot/dts/qcom/qcom-msm8226.dtsi")
s=p.read_text()
assert "#qcom,sensors = <6>;" in s
assert all(f"opp-{f}" in s for f in (300000000,384000000,600000000,787200000))
# Replace only the thermal-zones block, preserving all hardware mappings.
a=s.index("\n\tthermal-zones {")
b=s.index("\n\t timer {".replace(" timer","timer"),a) if "\n\ttimer {" in s[a:] else -1
assert b>a and s[a:b].count("thermal-sensors = <&tsens")==2
zones=[]
for name,idx in [("cpu0-thermal",5),("cpu1-thermal",2),("dory-tsens0",0),("dory-tsens1",1),("dory-tsens3",3),("dory-tsens4",4)]:
    trips=[]; maps=[]
    # Both CPU zones and the other four SoC sensors get the same conservative trips.
    for n,(temp,state) in enumerate(((45000,1),(50000,2),(55000,3))):
        label=f"dory_t{idx}_{n}"
        trips.append(f'{label}: trip{n} {{ temperature = <{temp}>; hysteresis = <2000>; type = "passive"; }};')
        cpus=", ".join(f"<&cpu{i} {state} {state}>" for i in range(4))
        maps.append(f'map{n} {{ trip = <&{label}>; cooling-device = {cpus}; }};')
    trips.append('trip3 { temperature = <60000>; hysteresis = <2000>; type = "critical"; };')
    zones.append(f'\t\t{name} {{\n\t\t\tpolling-delay-passive = <250>;\n\t\t\tpolling-delay = <1000>;\n\t\t\tthermal-sensors = <&tsens {idx}>;\n\t\t\ttrips {{\n\t\t\t\t'+'\n\t\t\t\t'.join(trips)+'\n\t\t\t};\n\t\t\tcooling-maps {\n\t\t\t\t'+'\n\t\t\t\t'.join(maps)+'\n\t\t\t};\n\t\t};')
s=s[:a]+"\n\tthermal-zones {\n"+"\n".join(zones)+"\n\t};\n"+s[b:]
p.write_text(s)
Path("out/stage09c-thermal-evidence.json").write_text(json.dumps(dict(tsens_ids=[0,1,2,3,4,5],cpu_opp_khz=[300000,384000,600000,787200],passive_trip_millic=[45000,50000,55000],critical_millic=60000,experimental_thresholds=True,gpu_unchanged=True,hardware_verified=False),indent=2)+"\n")
print("09C: six TSENS zones, passive cooling and 60C critical shutdown; stock OPP unchanged.")
