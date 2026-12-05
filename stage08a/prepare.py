#!/usr/bin/env python3
"""08A: expose the initialized GPU to read-only DRM metadata queries."""
from pathlib import Path
import difflib
base=Path("linux-6.18/drivers/gpu/drm/msm")
diff=[]
def edit(path, transform):
    p=base/path
    old=p.read_text()
    new=transform(old)
    assert new!=old,path
    diff.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),
                   fromfile="a/"+path,tofile="b/"+path))
    p.write_text(new)
def once(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b,1)
def adreno(s):
    s=once(s,'''		pm_runtime_disable(&pdev->dev);
		/* Diagnostic only: do not expose a working submit path yet. */
		return NULL;
''','''		if (ret < 0) {
			pm_runtime_disable(&pdev->dev);
			return NULL;
		}
		dev_info(&pdev->dev, "Stage08A: initialized GPU published for metadata queries\\n");
		return gpu;
''')
    return s
edit("adreno/adreno_device.c",adreno)
def drv(s):
    a='''	return gpu->funcs->get_param(gpu, file->driver_priv,
				     args->param, &args->value, &args->len);'''
    s=once(s,a,'''	/* Only metadata, not timestamp or hardware/performance counters. */
	switch (args->param) {
	case MSM_PARAM_GPU_ID:
	case MSM_PARAM_CHIP_ID:
	case MSM_PARAM_GMEM_SIZE:
	case MSM_PARAM_GMEM_BASE:
	case MSM_PARAM_MAX_FREQ:
	case MSM_PARAM_PRIORITIES:
	case MSM_PARAM_FAULTS:
	case MSM_PARAM_SUSPENDS:
		break;
	default:
		return -EOPNOTSUPP;
	}
'''+a)
    marker='static const struct drm_driver msm_gpu_driver = {'
    assert s.count(marker)==1
    prefix,tail=s.split(marker)
    tail=once(tail,'\t.ioctls             = msm_ioctls,\n\t.num_ioctls         = ARRAY_SIZE(msm_ioctls),',
              '\t.ioctls             = stage08a_ioctls,\n\t.num_ioctls         = ARRAY_SIZE(stage08a_ioctls),')
    return prefix+'''/* Headless diagnostic driver: no GEM allocation or submission ioctls. */
static const struct drm_ioctl_desc stage08a_ioctls[] = {
	DRM_IOCTL_DEF_DRV(MSM_GET_PARAM, msm_ioctl_get_param, DRM_RENDER_ALLOW),
};

'''+marker+tail
edit("msm_drv.c",drv)
# Dory A305B requires the SRAM supplier. Check before msm_gpu_probe()
# transfers ARM DMA ownership or allocates any GPU resources.
def wait_ocmem(s):
    s=once(s,'#include "adreno_gpu.h"\n',
           '#include <linux/of_platform.h>\n#include "adreno_gpu.h"\n')
    a="static int adreno_probe(struct platform_device *pdev)\n{\n"
    b='''static int adreno_probe(struct platform_device *pdev)
{
	if (of_machine_is_compatible("lg,dory")) {
		struct device_node *sram, *parent;
		struct platform_device *supplier;
		bool ready;

		sram = of_parse_phandle(pdev->dev.of_node, "sram", 0);
		if (!sram)
			return dev_err_probe(&pdev->dev, -EINVAL,
					     "Stage08A: missing SRAM phandle\\n");
		parent = of_get_parent(sram);
		of_node_put(sram);
		if (!parent)
			return -EINVAL;
		supplier = of_find_device_by_node(parent);
		of_node_put(parent);
		if (!supplier)
			return dev_err_probe(&pdev->dev, -EPROBE_DEFER,
					     "Stage08A: waiting for OCMEM device\\n");
		ready = !!platform_get_drvdata(supplier);
		put_device(&supplier->dev);
		if (!ready)
			return dev_err_probe(&pdev->dev, -EPROBE_DEFER,
					     "Stage08A: waiting for OCMEM provider\\n");
		dev_info(&pdev->dev, "Stage08A: OCMEM provider ready before GPU probe\\n");
	}
'''
    return once(s,a,b)
edit("adreno/adreno_device.c",wait_ocmem)
def report_ocmem(s):
    a='''		ret = adreno_gpu_ocmem_init(&adreno_gpu->base.pdev->dev,
					    adreno_gpu, &a3xx_gpu->ocmem);
		if (ret)
			goto fail;
'''
    return once(s,a,a+'''		dev_info(&pdev->dev, "Stage08A: OCMEM allocation %s\\n",
			 a3xx_gpu->ocmem.hdl ? "present" : "missing");
''')
edit("adreno/a3xx_gpu.c",report_ocmem)
Path("out/stage08a-metadata.diff").write_text("".join(diff))
print("Stage08A: retain successful init and suspend; headless GPU driver exports metadata GET_PARAM only.")
