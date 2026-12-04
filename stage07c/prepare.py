#!/usr/bin/env python3
"""Stage 07C: derive GPU IOMMU instance from the pinned Dory downstream sources."""
from pathlib import Path
import re
import json

stock=Path("stock/arch/arm/boot/dts/qcom")
base=Path("linux-6.18")
def node(s, start):
    i=s.index(start)
    a=s.index("{",i)
    depth=1
    b=a+1
    while depth:
        if s[b]=="{": depth+=1
        if s[b]=="}": depth-=1
        b+=1
    return s[a+1:b-1]
def cells(s, prop):
    m=re.search(r"(?m)^\s*"+re.escape(prop)+r"\s*=\s*<([^>]+)>\s*;",s)
    assert m,prop
    return [int(x,0) for x in m.group(1).split()]

legacy=node((stock/"msm-iommu-v1.dtsi").read_text(),"kgsl_iommu:")
override=node((stock/"msm8226-iommu.dtsi").read_text(),"&kgsl_iommu")
assert cells(legacy,"reg")==[0xfdb10000,0x10000]
assert 'qcom,iommu-enable-halt;' in override
assert 'qcom,needs-alt-core-clk;' in override
assert 'vdd-supply = <&gdsc_oxili_cx>;' in override
assert 'qcom,alt-vdd-supply = <&gdsc_oxili_gx>;' in override
contexts=[]
for label,addr,sid in (("gfx3d_user",0xfdb18000,0),("gfx3d_priv",0xfdb19000,1)):
    n=node(legacy,f"qcom,iommu-ctx@{addr:x}")
    assert re.search(r'label\s*=\s*"'+label+'"',n)
    assert cells(n,"reg")==[addr,0x1000]
    irq=cells(n,"interrupts")
    assert irq==[0,241,0],irq
    assert cells(n,"qcom,iommu-ctx-sids")==[sid]
    assert "qcom,secure-context;" not in n
    contexts.append({"label":label,"address":hex(addr),"sid":sid,"irq":irq[1]})

regs=cells(override,"qcom,iommu-bfb-regs")
vals=cells(override,"qcom,iommu-bfb-data")
assert len(regs)==len(vals)==12
assert regs==[0x204c,0x2050,0x2514,0x2540,0x256c,0x20ac,0x215c,0x220c,0x2314,0x2394,0x2414,0x2008]
assert all(0x2000<=x<0x2600 and x%4==0 for x in regs)
# Offset conversion follows upstream 06/12 + 10/12: BFB offsets relative to GR1.
driver=base/"drivers/iommu/arm/arm-smmu/qcom_iommu.c"
s=driver.read_text()
needle="static const struct of_device_id qcom_iommu_of_match[] = {"
assert s.count(needle)==1
assert all(x in s for x in ("struct qcom_iommu_bfb_reg","struct qcom_iommu_sid","struct qcom_iommu_cfg","ctx_restore","no_afe","ARM_V7S"))
cfg="""/* Dory MSM8226: BFB table from pinned downstream msm8226-iommu.dtsi.
 * Common non-TZ-managed support from Baryshkov's MSM8974 series.
 * Keep display/other SMMUs disabled. */
static const struct qcom_iommu_bfb_reg msm8226_gpu_bfb[] = {
"""+ "".join(f"\t{{ 0x{a-0x2000:03x}, 0x{b:08x} }},\n" for a,b in zip(regs,vals))+"""};
static const struct qcom_iommu_sid msm8226_gpu_sids[] = {
	{ .cbndx = 0, .sid = 0 },
	{ .cbndx = 1, .sid = 1 },
};
static const struct qcom_iommu_cfg msm8226_gpu_cfg = {
	.no_stall = true,
	.fmt = ARM_V7S,
	.no_afe = true,
	.ctx_restore = true,
	.bfb = msm8226_gpu_bfb,
	.num_bfb = ARRAY_SIZE(msm8226_gpu_bfb),
	.sids = msm8226_gpu_sids,
	.num_sids = ARRAY_SIZE(msm8226_gpu_sids),
};
"""
s=s.replace(needle,cfg+"\n"+needle+'\n\t{ .compatible = "qcom,msm8226-gpu-iommu", .data = &msm8226_gpu_cfg },')
driver.write_text(s)
dts=base/"arch/arm/boot/dts/qcom/qcom-apq8026-lg-dory.dts"
s=dts.read_text()
assert '&gpu {\n\tstatus = "okay";\n};' in s
assert '&mdss {\n\tstatus = "disabled";\n};' in s
s+="""
/* Stage 07C experimental GPU-only SMMU, checked against Dory stock.
 * Upstream MSM8974 layout convention, MSM8226-specific BFB settings.
 * Same MMCC clocks/power domain as the existing upstream GPU node.
 */
&soc {
    dory_gpu_iommu: iommu@fdb10000 {
        compatible = "qcom,msm8226-gpu-iommu";
        reg = <0xfdb10000 0x2600>;
        #address-cells = <1>;
        #size-cells = <1>;
        #iommu-cells = <1>;
        ranges = <0 0xfdb18000 0x2000>;
        clocks = <&mmcc OXILICX_AHB_CLK>,
                 <&mmcc OXILICX_AXI_CLK>,
                 <&mmcc OXILI_GFX3D_CLK>;
        clock-names = "iface", "bus", "tbu";
        power-domains = <&mmcc OXILICX_GDSC>;

        iommu-ctx@0 {
            compatible = "qcom,msm-iommu-v1-ns";
            reg = <0 0x1000>;
            interrupts = <GIC_SPI 241 IRQ_TYPE_LEVEL_HIGH>;
        };
        iommu-ctx@1000 {
            compatible = "qcom,msm-iommu-v1-ns";
            reg = <0x1000 0x1000>;
            interrupts = <GIC_SPI 241 IRQ_TYPE_LEVEL_HIGH>;
        };
    };
};
&gpu {
    iommus = <&dory_gpu_iommu 0>;
};
"""
dts.write_text(s)
out=Path("out")
(out/"iommu-evidence.json").write_text(json.dumps({
    "stock_commit":"04a77e80d63a6b792970c8567447f70d76ac7be4",
    "contexts":contexts,"bfb":list(zip(regs,vals)),
    "hardware_verified":False,
    "assumptions":["MSM8974 non-TZ common driver behavior applies to MSM8226",
                   "upstream GPU MMCC CX domain and TBU clock are sufficient",
                   "short-descriptor format and no-AFE behavior match this GPU"],
    "unresolved":["OCMEM clock","GPU vdd/vddcx mapping","firmware","rendering","display"]
},indent=2)+"\n")
print("Stock GPU IOMMU addresses, context IDs, IRQ and BFB checked; generated MSM8226 candidate.")
