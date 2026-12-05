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
Path("out/stage08a-metadata.diff").write_text("".join(diff))
print("Stage08A: retain successful init and suspend; headless GPU driver exports metadata GET_PARAM only.")
