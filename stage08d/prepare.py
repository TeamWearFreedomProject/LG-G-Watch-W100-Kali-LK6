#!/usr/bin/env python3
"""Integrated Dory KMS candidate. Stock panel packets, normal display context only."""
from pathlib import Path
import json,re,difflib
base=Path("linux-6.18")
out=Path("out")
stock=Path("stock/arch/arm/boot/dts")
diff=[]
def edit(path,fn):
    p=base/path
    a=p.read_text(); b=fn(a)
    assert a!=b,path
    p.write_text(b)
    diff.extend(difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile="a/"+path,tofile="b/"+path))
def once(s,a,b):
    assert s.count(a)==1,repr(a)
    return s.replace(a,b,1)
def iommu(s):
    # Same provider and SCM path proven in 08D2B. Only permit the MDP client.
    s=once(s,'if (of_device_is_compatible(args->np, "lg,dory-display-iommu-diagnostic"))\n\t\treturn -EOPNOTSUPP;',
        '''if (of_device_is_compatible(args->np, "lg,dory-display-iommu-diagnostic") &&
	    (args->args_count != 1 || asid != 0 ||
	     !of_device_is_compatible(dev->of_node, "qcom,msm8226-mdp5")))
		return -EOPNOTSUPP;''')
    a=s.index('\tif (!of_device_is_compatible(dev->parent->of_node,\n\t\t\t\t     "lg,dory-display-iommu-diagnostic")) {')
    b=s.index('\n\tret = get_asid(dev->of_node);',a)
    block=s[a:b]
    assert 'devm_request_irq' in block
    middle=block.split('\n',2)[2].rsplit('\n\t}',1)[0]
    s=s[:a]+''.join(line[1:] if line.startswith('\t') else line for line in middle.splitlines(True))+'\n'+s[b:]
    s=once(s,'static const struct qcom_iommu_cfg dory_display_diag_cfg = {\n\t.fmt = ARM_V7S,\n};',
        'static const struct qcom_iommu_cfg dory_display_diag_cfg = {\n\t.fmt = ARM_V7S,\n\t.no_afe = true,\n\t.no_stall = true,\n\t.ctx_restore = true,\n};')
    # Restore only the ordinary context after proven SCM resume. No BFB/SMR writes.
    s=once(s,'\t\tdev_info(dev, "Stage08D2B: display SCM restore success, context 0\\n");\n\t\treturn 0;',
        '''		for (i = 0; i <= qcom_iommu->max_asid; i++) {
			struct qcom_iommu_ctx *ctx = qcom_iommu->ctxs[i];

			if (ctx && ctx->domain && !ctx->secured_ctx)
				qcom_iommu_program_ctx(qcom_iommu, ctx);
		}
		dev_info(dev, "Stage08D: display SCM resume, normal context restored if attached\\n");
		return 0;''')
    s=once(s,'\tfsr = iommu_readl(ctx, ARM_SMMU_CB_FSR);',
        '''	/* Shared IRQ can arrive before context attach. Do not touch an
	 * unclocked/unattached bank. */
	if (!ctx->domain)
		return IRQ_NONE;
	fsr = iommu_readl(ctx, ARM_SMMU_CB_FSR);''')
    s=once(s,'\t/* Ensure that the domain is finalized */\n\tpm_runtime_get_sync(qcom_iommu->dev);',
        '\t/* Ensure that the domain is finalized */\n\tret = pm_runtime_resume_and_get(qcom_iommu->dev);\n\tif (ret < 0)\n\t\treturn ret;')
    s=s.replace('display context %u registered, IRQ held','display context %u registered, IRQ enabled').replace('display IOMMU registered, secure-id=%u, DMA held','display IOMMU registered, secure-id=%u, MDP only')
    return s
edit("drivers/iommu/arm/arm-smmu/qcom_iommu.c",iommu)
def board(s):
    s=once(s,'compatible = "lg,dory-mdp5-diagnostic";','compatible = "qcom,msm8226-mdp5", "qcom,mdp5";\n    iommus = <&dory_display_iommu 0>;')
    s=once(s,'&mdss_dsi0 {\n    status = "disabled";\n};','''&mdss_dsi0 {
    vdd-supply = <&dory_l18>;
    vdda-supply = <&dory_l4>;
    vddio-supply = <&pm8226_l8>;
    status = "okay";
    panel@0 {
        compatible = "lg,dory-nt35310";
        reg = <0>;
        reset-gpios = <&tlmm 25 1>;
        backlight = <&dory_backlight>;
        port {
            dory_panel_in: endpoint {
                remote-endpoint = <&mdss_dsi0_out>;
            };
        };
    };
};''')
    s+='''
&mdss_dsi0_out {
    remote-endpoint = <&dory_panel_in>;
};
&blsp1_i2c3 {
    status = "okay";
    dory_backlight: backlight@38 {
        compatible = "lg,dory-lm3530";
        reg = <0x38>;
        enable-gpios = <&tlmm 108 0>;
    };
};
&rpm_requests {
    regulators {
        dory_l18: l18 {
            regulator-min-microvolt = <3000000>;
            regulator-max-microvolt = <3300000>;
        };
        dory_l4: l4 {
            regulator-min-microvolt = <1200000>;
            regulator-max-microvolt = <1200000>;
        };
    };
};
'''
    return s
common=(stock/"qcom/msm8226-mdss.dtsi").read_text()
panel=(stock/"apq8026-dory/apq8026-dory-panel.dtsi").read_text()
assert 'qcom,platform-reset-gpio = <&msmgpio 25 0>;' in common
assert 'qcom,platform-te-gpio = <&msmgpio 24 0>;' in common
assert 'vdd-supply = <&pm8226_l18>;' in panel
assert 'qcom,mdss-dsi-on-command-state = "dsi_hs_mode";' in panel
assert 'qcom,mdss-dsi-reset-sequence = <1 10>, <0 10>, <1 10>;' in panel
rev11=(stock/"apq8026-dory-rev-11.dts").read_text()
rev10=(stock/"apq8026-dory/apq8026-dory-rev-10.dtsi").read_text()
assert '#include "apq8026-dory/apq8026-dory-rev-10.dtsi"' in rev11
assert 'lm3530,en_gpio = <&msmgpio 108 0x00>;' in rev10
assert all(x in panel for x in ('lm3530,max_current = /bits/ 8 <0x02>;', 'lm3530,default_brt = /bits/ 8 <0x10>;', 'lm3530,max_brt = /bits/ 8 <0x60>;', 'lm3530,linear_map = /bits/ 8 <1>;', 'lm3530,no_regulator;'))
edit("arch/arm/boot/dts/qcom/qcom-apq8026-lg-dory.dts",board)
# Export stock packets as source, preserving exact packet data type and delays.
e=json.loads((out/"stage08d1-display-evidence.json").read_text())
assert e["width"]==e["height"]==280 and e["mode"]=="command"
assert e["timings"]=={"h-front-porch":11,"h-back-porch":37,"h-pulse-width":8,"v-front-porch":30,"v-back-porch":16,"v-pulse-width":1}
lines=["/* Generated from pinned GPL stock NT35310 device tree. */"]
for name in ("on","off"):
    lines.append("static const struct dory_packet "+name+"_seq[] = {")
    for q in e["panel_"+name+"_packets"]:
        b=bytes.fromhex(q["payload"])
        assert len(b)<=40 and q["vc"]==0 and q["ack"]==0
        lines.append("    { "+q["type"]+", "+str(q["delay_ms"])+", "+str(len(b))+", { "+",".join("0x%02x"%v for v in b)+" } },")
    lines.append("};")
pp=base/"drivers/gpu/drm/panel"
(pp/"dory-nt35310-seq.h").write_text("\n".join(lines)+"\n")
(pp/"panel-dory-nt35310.c").write_text(Path("stage08d/panel.c").read_text())
with (pp/"Makefile").open("a") as f: f.write("\nobj-y += panel-dory-nt35310.o\n")
bl=base/"drivers/video/backlight"
(bl/"dory-lm3530.c").write_text(Path("stage08d/backlight.c").read_text())
with (bl/"Makefile").open("a") as f: f.write("\nobj-y += dory-lm3530.o\n")
# Prevent the kernel client from automatically enabling panel/scanout.
edit("drivers/gpu/drm/msm/msm_kms.c",lambda s:once(s,"\tdrm_client_setup(ddev, NULL);",
    '\tif (!of_machine_is_compatible("lg,dory"))\n\t\tdrm_client_setup(ddev, NULL);'))
# Include of.h explicitly for the machine guard.
k=base/"drivers/gpu/drm/msm/msm_kms.c"
s=k.read_text()
if "#include <linux/of.h>" not in s:
    k.write_text("#include <linux/of.h>\n"+s)
# Guard the important upstream MDP PM call before disabling old scanout.
edit("drivers/gpu/drm/msm/disp/mdp5/mdp5_kms.c",lambda s:once(s,
    "\tpm_runtime_get_sync(&pdev->dev);\n\tfor (i = 0; i < MDP5_INTF_NUM_MAX; i++) {",
    "\tret = pm_runtime_resume_and_get(&pdev->dev);\n\tif (ret < 0)\n\t\tgoto fail;\n\tfor (i = 0; i < MDP5_INTF_NUM_MAX; i++) {"))
(out/"stage08d-integrated.diff").write_text("".join(diff))
print("08D: real MDP5 and command-mode panel; no automatic modeset; normal IOMMU context only.")
