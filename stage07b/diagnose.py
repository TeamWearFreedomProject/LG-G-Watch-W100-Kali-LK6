#!/usr/bin/env python3
"""Stage 07B: expose exact driver failures without changing power or DMA wiring."""
from pathlib import Path
base=Path("linux-6.18/drivers/gpu/drm/msm")
p=base/"msm_gpu_devfreq.c"
s=p.read_text()
old='DRM_DEV_ERROR(&gpu->pdev->dev, "Couldn\'t initialize GPU devfreq");'
# Match the exact Linux 6.18 source, including its newline escape.
old='DRM_DEV_ERROR(&gpu->pdev->dev, "Couldn\'t initialize GPU devfreq\\n");'
assert s.count(old)==1
s=s.replace(old,'DRM_DEV_ERROR(&gpu->pdev->dev, "Stage07B: GPU devfreq error %ld\\n", PTR_ERR(df->devfreq));')
p.write_text(s)
p=base/"msm_gpu.c"
s=p.read_text()
old='gpu->vm = gpu->funcs->create_vm(gpu, pdev);\n\tif (IS_ERR(gpu->vm)) {\n\t\tret = PTR_ERR(gpu->vm);'
assert s.count(old)==1
s=s.replace(old,old+'\n\t\tdev_err(&pdev->dev, "Stage07B: GPU virtual memory creation failed: %d\\n", ret);')
p.write_text(s)
p=base/"adreno/adreno_device.c"
s=p.read_text()
old='dev_warn(drm->dev, "failed to load adreno gpu\\n");'
assert s.count(old)==1
s=s.replace(old,'dev_warn(drm->dev, "Stage07B: failed to load adreno gpu: %ld\\n", PTR_ERR(gpu));')
p.write_text(s)
print("Stage 07B: log exact devfreq, GPU VM and GPU init errors; no hardware mappings changed.")
