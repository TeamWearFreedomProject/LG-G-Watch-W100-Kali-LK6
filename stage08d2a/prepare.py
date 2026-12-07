#!/usr/bin/env python3
"""08D2A: display IOMMU provider registration and powered MDP revision read.
Do not attach DMA clients, touch secure context banks, or enable scanout."""
from pathlib import Path
import re,json,difflib
base=Path("linux-6.18")
out=Path("out")
stock=Path("stock/arch/arm/boot/dts/qcom")
legacy=(stock/"msm-iommu-v1.dtsi").read_text().split("mdp_iommu:",1)[1].split("venus_iommu:",1)[0]
override=(stock/"msm8226-iommu.dtsi").read_text().split("&mdp_iommu {",1)[1].split("};",1)[0]
def cells(s,name):
    return [int(x,0) for x in re.search(re.escape(name)+r'\s*=\s*<([^>]+)>;',s).group(1).split()]
assert cells(legacy,"reg")==[0xfd928000,0x10000]
assert cells(legacy,"qcom,iommu-secure-id")==[1]
ctx=legacy.split("qcom,iommu-ctx@fd930000 {",1)[1].split("};",1)[0]
assert cells(ctx,"reg")==[0xfd930000,0x1000]
assert cells(ctx,"interrupts")==[0,47,0]
assert cells(ctx,"qcom,iommu-ctx-sids")==[0]
assert "qcom,secure-context;" not in ctx
assert legacy.count("qcom,secure-context;")==2
assert "vdd-supply = <&gdsc_mdss>;" in override
regs=cells(override,"qcom,iommu-bfb-regs")
vals=cells(override,"qcom,iommu-bfb-data")
assert len(regs)==len(vals)==18
(out/"stage08d2-evidence.json").write_text(json.dumps({
 "stock_commit":"04a77e80d63a6b792970c8567447f70d76ac7be4",
 "base":"0xfd928000","context0":"0xfd930000","sid":0,"spi":47,"secure_id":1,
 "secure_contexts_omitted":["0xfd931000","0xfd932000"],
 "bfb_reference_only":list(zip(regs,vals)),
 "assumptions":["MDSS AHB and AXI clocks serve the display IOMMU provider"],
 "not_enabled":["display IOMMU runtime programming","SCM restore","DMA clients","KMS","DSI host","panel","backlight"],
 "hardware_verified":False},indent=2)+"\n")
diff=[]
def edit(path,fn):
    p=base/path
    s=p.read_text()
    t=fn(s)
    assert t!=s,path
    diff.extend(difflib.unified_diff(s.splitlines(True),t.splitlines(True),fromfile="a/"+path,tofile="b/"+path))
    p.write_text(t)
def once(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b,1)
def board(s):
    s=once(s,'&mdss_mdp {\n    status = "disabled";\n};',
        '&mdss_mdp {\n    compatible = "lg,dory-mdp5-diagnostic";\n    status = "okay";\n};')
    return s+"""
/* 08D2A: only normal context 0 is represented; no display iommus
 * consumer link, no global reset, no secure context or scanout. */
&soc {
    dory_display_iommu: iommu@fd928000 {
        compatible = "lg,dory-display-iommu-diagnostic";
        reg = <0xfd928000 0x2600>;
        #address-cells = <1>;
        #size-cells = <1>;
        #iommu-cells = <1>;
        ranges = <0 0xfd930000 0x1000>;
        clocks = <&mmcc MDSS_AHB_CLK>, <&mmcc MDSS_AXI_CLK>;
        clock-names = "iface", "bus";
        power-domains = <&mmcc MDSS_GDSC>;
        qcom,iommu-secure-id = <1>;
        iommu-ctx@0 {
            compatible = "qcom,msm-iommu-v1-ns";
            reg = <0 0x1000>;
            interrupts = <GIC_SPI 47 IRQ_TYPE_LEVEL_HIGH>;
        };
    };
};
"""
edit("arch/arm/boot/dts/qcom/qcom-apq8026-lg-dory.dts",board)
def iommu(s):
    marker="static const struct of_device_id qcom_iommu_of_match[] = {"
    s=once(s,marker,'''/* Registration-only candidate. No global or context programming. */
static const struct qcom_iommu_cfg dory_display_diag_cfg = {
	.fmt = ARM_V7S,
};

'''+marker+'''
	{ .compatible = "lg,dory-display-iommu-diagnostic", .data = &dory_display_diag_cfg },''')
    # Block clients even if a consumer phandle is accidentally introduced.
    a="\tunsigned asid = args->args[0];\n"
    s=once(s,a,a+'''
	if (of_device_is_compatible(args->np, "lg,dory-display-iommu-diagnostic"))
		return -EOPNOTSUPP;
''')
    # Registration-only context: don't access context registers or install IRQ
    # handler while no domain exists. Keep generic driver behavior unchanged.
    a='''	ret = devm_request_irq(dev, irq,
			       qcom_iommu_fault,
			       IRQF_SHARED,
			       "qcom-iommu-fault",
			       ctx);
	if (ret) {
		dev_err(dev, "failed to request IRQ %u\\n", irq);
		return ret;
	}
'''
    s=once(s,a,'''	if (!of_device_is_compatible(dev->parent->of_node,
				     "lg,dory-display-iommu-diagnostic")) {
'''+''.join('\t'+line if line.strip() else line for line in a.splitlines(True))+'''	}
''')
    a="\tqcom_iommu->ctxs[ctx->asid] = ctx;\n"
    s=once(s,a,a+'''	if (of_device_is_compatible(dev->parent->of_node,
				    "lg,dory-display-iommu-diagnostic"))
		dev_info(dev, "Stage08D2A: display context %u registered, IRQ held\\n", ctx->asid);
''')
    a="\tif (qcom_iommu->local_base) {\n\t\tpm_runtime_get_sync(dev);"
    s=once(s,a,'''	if (of_device_is_compatible(dev->of_node, "lg,dory-display-iommu-diagnostic"))
		dev_info(dev, "Stage08D2A: display IOMMU registered, secure-id=%u, DMA held\\n",
			 qcom_iommu->sec_id);

'''+a)
    a="\tret = clk_bulk_prepare_enable(CLK_NUM, qcom_iommu->clks);\n"
    s=once(s,a,'''	/* This diagnostic must not invoke SCM or configure the display SMMU. */
	if (of_device_is_compatible(dev->of_node, "lg,dory-display-iommu-diagnostic"))
		return -EOPNOTSUPP;

'''+a)
    return s
edit("drivers/iommu/arm/arm-smmu/qcom_iommu.c",iommu)
def mdp(s):
    marker="void __init msm_mdp_register(void)"
    s=once(s,marker,'''/* Separate driver so normal KMS callbacks cannot run against a diagnostic
 * device without a drm_device. Read only the upstream version register. */
static int dory_mdp5_diag_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct clk *core;
	void __iomem *mmio;
	u32 version;
	int ret, irq, suspend_ret;

	mmio = devm_platform_ioremap_resource_byname(pdev, "mdp_phys");
	if (IS_ERR(mmio))
		return PTR_ERR(mmio);
	core = devm_clk_get(dev, "core");
	if (IS_ERR(core))
		return PTR_ERR(core);
	irq = platform_get_irq(pdev, 0);
	if (irq < 0)
		return irq;
	ret = pm_runtime_resume_and_get(dev->parent);
	if (ret < 0)
		return dev_err_probe(dev, ret, "Stage08D2A: MDSS resume failed\\n");
	/* Same initial core rate as upstream mdp5_init and stock maximum. */
	ret = clk_set_rate(core, 200000000);
	if (ret)
		goto out;
	if (!clk_get_rate(core) || clk_get_rate(core) > 200000000) {
		ret = -ERANGE;
		goto out;
	}
	ret = clk_prepare_enable(core);
	if (ret)
		goto out;
	version = readl_relaxed(mmio + REG_MDP5_HW_VERSION);
	clk_disable_unprepare(core);
	if (!version || version == U32_MAX) {
		dev_err(dev, "Stage08D2A: invalid MDP version 0x%08x\\n", version);
		ret = -EIO;
		goto out;
	}
	dev_info(dev, "Stage08D2A: MDP5 version v%u.%u raw=0x%08x irq=%d\\n",
		 (unsigned int)FIELD(version, MDP5_HW_VERSION_MAJOR),
		 (unsigned int)FIELD(version, MDP5_HW_VERSION_MINOR), version, irq);
	ret = 0;
out:
	suspend_ret = pm_runtime_put_sync(dev->parent);
	if (suspend_ret < 0)
		dev_warn(dev, "Stage08D2A: MDSS suspend result=%d\\n", suspend_ret);
	return ret;
}
static const struct of_device_id dory_mdp5_diag_match[] = {
	{ .compatible = "lg,dory-mdp5-diagnostic" },
	{}
};
static struct platform_driver dory_mdp5_diag_driver = {
	.probe = dory_mdp5_diag_probe,
	.driver = {
		.name = "dory-mdp5-diag",
		.of_match_table = dory_mdp5_diag_match,
	},
};

'''+marker)
    s=once(s,"\tplatform_driver_register(&mdp5_driver);",
        "\tplatform_driver_register(&mdp5_driver);\n\tif (platform_driver_register(&dory_mdp5_diag_driver))\n\t\tpr_err(\"Stage08D2A: diagnostic MDP driver registration failed\\n\");")
    s=once(s,"\tplatform_driver_unregister(&mdp5_driver);",
        "\tplatform_driver_unregister(&dory_mdp5_diag_driver);\n\tplatform_driver_unregister(&mdp5_driver);")
    return s
edit("drivers/gpu/drm/msm/disp/mdp5/mdp5_kms.c",mdp)
(out/"stage08d2-display.diff").write_text("".join(diff))
print("08D2A: display provider registration only; powered MDP revision probe, no KMS.")
