#!/usr/bin/env python3
"""Dory 07F: one-shot A3xx hardware initialization, then runtime suspend."""
from pathlib import Path
import difflib
base=Path("linux-6.18/drivers/gpu/drm/msm")
diff=[]
def edit(path, pairs):
    p=base/path
    old=p.read_text()
    s=old
    for a,b in pairs:
        assert s.count(a)==1,(path,a)
        s=s.replace(a,b,1)
    diff.extend(difflib.unified_diff(old.splitlines(True),s.splitlines(True),
                   fromfile="a/"+path,tofile="b/"+path))
    p.write_text(s)
edit("adreno/adreno_device.c", [
    ("struct msm_gpu *adreno_load_gpu(struct drm_device *dev)\n{\n",
     "struct msm_gpu *adreno_load_gpu(struct drm_device *dev)\n{\n\tstatic bool dory_init_attempted;\n"),
    ('''\tif (of_machine_is_compatible("lg,dory")) {
		dev_info(&pdev->dev,
			 "Stage07E: firmware lookup passed; hardware start deliberately held\\n");
		return NULL;
	}
'''.replace("\\t","\t"),
     '''	if (of_machine_is_compatible("lg,dory")) {
		if (dory_init_attempted) {
			dev_info(&pdev->dev, "Stage07F: already attempted; reboot before retry\\n");
			return NULL;
		}
		dory_init_attempted = true;
		dev_info(&pdev->dev, "Stage07F: firmware ready; one-shot init starting\\n");
	}
'''),
    ("\tmutex_lock(&gpu->lock);\n\tret = msm_gpu_hw_init(gpu);",
     '\tdev_info(&pdev->dev, "Stage07F: runtime resume complete; entering hw_init\\n");\n\tmutex_lock(&gpu->lock);\n\tret = msm_gpu_hw_init(gpu);'),
    ("\tpm_runtime_put_autosuspend(&pdev->dev);\n",
     '''	if (of_machine_is_compatible("lg,dory")) {
		dev_info(&pdev->dev, "Stage07F: hardware init returned success\\n");
		ret = pm_runtime_put_sync_suspend(&pdev->dev);
		dev_info(&pdev->dev, "Stage07F: runtime suspend result: %d\\n", ret);
		pm_runtime_disable(&pdev->dev);
		/* Diagnostic only: do not expose a working submit path yet. */
		return NULL;
	}

	pm_runtime_put_autosuspend(&pdev->dev);
''')
])
edit("msm_gpu.c", [
    ("\tret = enable_clk(gpu);\n\tif (ret)\n\t\treturn ret;\n\n\tret = enable_axi(gpu);\n\tif (ret)\n\t\treturn ret;",
     '''	ret = enable_clk(gpu);
	if (ret) {
		disable_pwrrail(gpu);
		return ret;
	}

	if (of_machine_is_compatible("lg,dory")) {
		unsigned long rate = gpu->core_clk ? clk_get_rate(gpu->core_clk) : 0;

		dev_info(&gpu->pdev->dev, "Stage07F: core clock after enable: %lu Hz\\n", rate);
		if (rate < 19000000UL || rate > 450000000UL) {
			dev_err(&gpu->pdev->dev, "Stage07F: core clock out of known range; aborting\\n");
			disable_clk(gpu);
			disable_pwrrail(gpu);
			return -ERANGE;
		}
	}

	ret = enable_axi(gpu);
	if (ret) {
		disable_clk(gpu);
		disable_pwrrail(gpu);
		return ret;
	}'''),
    ('#include <linux/devcoredump.h>\n','#include <linux/devcoredump.h>\n#include <linux/of.h>\n')
])
edit("adreno/a3xx_gpu.c", [
    ("\t/* Load PM4: */", '\tdev_info(&gpu->pdev->dev, "Stage07F: loading PM4 microcode\\n");\n\t/* Load PM4: */'),
    ("\t/* Load PFP: */", '\tdev_info(&gpu->pdev->dev, "Stage07F: loading PFP microcode\\n");\n\t/* Load PFP: */'),
    ("\treturn a3xx_me_init(gpu) ? 0 : -EINVAL;",
     '''	dev_info(&gpu->pdev->dev, "Stage07F: entering micro-engine ring init\\n");
	ret = a3xx_me_init(gpu) ? 0 : -EINVAL;
	dev_info(&gpu->pdev->dev, "Stage07F: micro-engine init result: %d\\n", ret);
	return ret;''')
])
Path("out/stage07f-hw-init.diff").write_text("".join(diff))
print("Stage07F: one attempt after firmware lookup, stock OPP, clock sanity check, internal ring init only, suspend on success.")
