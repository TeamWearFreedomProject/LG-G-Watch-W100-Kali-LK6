#!/usr/bin/env python3
"""07E: expose existing OCMEM clock and validate firmware without starting GPU."""
from pathlib import Path
import difflib
base=Path("linux-6.18")
diff=[]
def edit(path, fn):
    p=base/path
    old=p.read_text()
    new=fn(old)
    assert new!=old,path
    diff.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="a/"+path,tofile="b/"+path))
    p.write_text(new)
def once(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b,1)
# MSM8226 uses the MSM8974 RPM descriptor. The OCMEM resource already
# exists and is handed off through the ICC table, but is absent from
# the CCF provider table. Do not invent a fixed-rate clock or RPM ID.
def rpm(s):
    assert 'DEFINE_CLK_SMD_RPM(ocmemgx, QCOM_SMD_RPM_MEM_CLK, 2);' in s
    assert '{ .compatible = "qcom,rpmcc-msm8226", .data = &rpm_clk_msm8974 },' in s
    a="static struct clk_smd_rpm *msm8974_clks[] = {\n"
    return once(s,a,a+"\t[RPM_SMD_OCMEMGX_CLK] = &clk_smd_rpm_ocmemgx_clk,\n\t[RPM_SMD_OCMEMGX_A_CLK] = &clk_smd_rpm_ocmemgx_a_clk,\n")
edit("drivers/clk/qcom/clk-smd-rpm.c",rpm)
def oc(s):
    s=once(s,'\tWARN_ON(clk_set_rate(ocmem->core_clk, 1000) < 0);',
        '\tret = clk_set_rate(ocmem->core_clk, 1000);\n\tif (ret)\n\t\treturn dev_err_probe(dev, ret, "Stage07E: OCMEM rate request failed\\n");')
    s=once(s,'\tplatform_set_drvdata(pdev, ocmem);\n',
        '\tplatform_set_drvdata(pdev, ocmem);\n\tdev_info(dev, "Stage07E: OCMEM provider ready\\n");\n')
    return s
edit("drivers/soc/qcom/ocmem.c",oc)
# Registration alone is not HW init. Keep the actual GPU start blocked
# in this diagnostic build; verify firmware lookup on an explicit open.
def adreno(s):
    a='\tret = adreno_load_fw(adreno_gpu);\n\tif (ret)\n\t\treturn NULL;\n'
    b='''	ret = adreno_load_fw(adreno_gpu);
	if (ret) {
		dev_err(&pdev->dev, "Stage07E: firmware lookup failed: %d\\n", ret);
		return NULL;
	}

	if (of_machine_is_compatible("lg,dory")) {
		dev_info(&pdev->dev,
			 "Stage07E: firmware lookup passed; hardware start deliberately held\\n");
		return NULL;
	}
'''
    return once(s,a,b)
edit("drivers/gpu/drm/msm/adreno/adreno_device.c",adreno)
# Existing resume silently ignores a failed OPP request. Preserve all
# stock OPP entries and voltage data; propagate the failure instead.
def gpu(s):
    a='\tif (gpu->core_clk && gpu->fast_rate)\n\t\tdev_pm_opp_set_rate(&gpu->pdev->dev, gpu->fast_rate);'
    b='''	if (gpu->core_clk && gpu->fast_rate) {
		int ret = dev_pm_opp_set_rate(&gpu->pdev->dev, gpu->fast_rate);

		if (ret) {
			dev_err(&gpu->pdev->dev, "Stage07E: core OPP request failed: %d\\n", ret);
			return ret;
		}
	}'''
    return once(s,a,b)
edit("drivers/gpu/drm/msm/msm_gpu.c",gpu)
Path("out/stage07e-ocmem.diff").write_text("".join(diff))
print("07E: existing RPM OCMEM clock exposed, provider diagnostics, firmware-only gate. No GPU start or new voltage/OPP.")
