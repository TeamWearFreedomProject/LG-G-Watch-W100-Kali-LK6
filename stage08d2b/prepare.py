#!/usr/bin/env python3
"""08D2B: exercise the real display IOMMU runtime PM / SCM restore path.
Only normal context 0; no consumer, DMA, global reset or secure bank access."""
from pathlib import Path
import difflib,json
out=Path("out")
base=Path("linux-6.18")
path=base/"drivers/iommu/arm/arm-smmu/qcom_iommu.c"
old=path.read_text()
s=old
def once(s,a,b):
    assert s.count(a)==1,repr(a)
    return s.replace(a,b,1)

a=r'''	/* This diagnostic must not invoke SCM or configure the display SMMU. */
	if (of_device_is_compatible(dev->of_node, "lg,dory-display-iommu-diagnostic"))
		return -EOPNOTSUPP;

'''
b=r'''	/* 08D2B: exercise the same SCM restore call as the ordinary
	 * secure-world-managed provider. Do not attach a DMA master or
	 * reset global stream mappings. No BFB writes in this stage.
	 */
	if (of_device_is_compatible(dev->of_node, "lg,dory-display-iommu-diagnostic")) {
		if (qcom_iommu->non_secure || qcom_iommu->sec_id != 1)
			return -EINVAL;
		ret = clk_bulk_prepare_enable(CLK_NUM, qcom_iommu->clks);
		if (ret) {
			dev_err(dev, "Stage08D2B: display clock enable failed: %d\n", ret);
			return ret;
		}

		ret = qcom_scm_restore_sec_cfg(qcom_iommu->sec_id, 0);
		if (ret) {
			dev_err(dev, "Stage08D2B: display SCM restore failed: %d\n", ret);
			clk_bulk_disable_unprepare(CLK_NUM, qcom_iommu->clks);
			return ret < 0 ? ret : -EIO;
		}
		dev_info(dev, "Stage08D2B: display SCM restore success, context 0\n");
		return 0;
	}

'''
s=once(s,a,b)
# Preserve the existing refusal of all DMA consumers. A successful
# secure-world restore does not prove context translation or scanout.
assert 'if (of_device_is_compatible(args->np, "lg,dory-display-iommu-diagnostic"))\n\t\treturn -EOPNOTSUPP;' in s
assert 'static const struct qcom_iommu_cfg dory_display_diag_cfg = {\n\t.fmt = ARM_V7S,\n};' in s

a=r'''static int __maybe_unused qcom_iommu_suspend(struct device *dev)
{
	struct qcom_iommu_dev *qcom_iommu = dev_get_drvdata(dev);

	clk_bulk_disable_unprepare(CLK_NUM, qcom_iommu->clks);

	return 0;
}'''
b=a.replace("\n\treturn 0;",r'''
	if (of_device_is_compatible(dev->of_node, "lg,dory-display-iommu-diagnostic"))
		dev_info(dev, "Stage08D2B: display runtime suspend success\n");
	return 0;''')
s=once(s,a,b)
# No direct reads of the context banks until a working SCM path is proven.
path.write_text(s)
(out/"stage08d2b-runtime.diff").write_text("".join(difflib.unified_diff(old.splitlines(True),s.splitlines(True),fromfile="a/"+str(path),tofile="b/"+str(path))))
e=json.loads((out/"stage08d2-evidence.json").read_text())
e.update(stage="08D2B",runtime_pm_enabled=True,scm_restore_candidate=True,
         not_enabled=["DMA clients","IOMMU mappings","KMS","DSI host","panel","backlight"],
         hardware_verified=False)
(out/"stage08d2b-evidence.json").write_text(json.dumps(e,indent=2)+"\n")
print("08D2B: SCM restore and runtime PM only, all DMA consumers still blocked.")
