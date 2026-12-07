#!/usr/bin/env python3
"""08B/C: retain Dory bring-up fixes, restore upstream MSM userspace ABI."""
from pathlib import Path
import difflib
base=Path("linux-6.18/drivers/gpu/drm/msm")
diff=[]
def edit(path, fn):
    p=base/path
    old=p.read_text()
    new=fn(old)
    assert new != old, path
    diff.extend(difflib.unified_diff(old.splitlines(True),new.splitlines(True),
                fromfile="a/"+path,tofile="b/"+path))
    p.write_text(new)
def once(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b,1)
def drv(s):
    start=s.index("\t/* Only metadata, not timestamp or hardware/performance counters. */")
    end=s.index("\treturn gpu->funcs->get_param",start)
    s=s[:start]+s[end:]
    start=s.index("/* Headless diagnostic driver: no GEM allocation or submission ioctls. */")
    end=s.index("static const struct drm_driver msm_gpu_driver = {",start)
    s=s[:start]+s[end:]
    s=once(s,"\t.ioctls             = stage08a_ioctls,\n\t.num_ioctls         = ARRAY_SIZE(stage08a_ioctls),",
        "\t.ioctls             = msm_ioctls,\n\t.num_ioctls         = ARRAY_SIZE(msm_ioctls),")
    return s
edit("msm_drv.c",drv)
def a3xx(s):
    a='''		dev_info(&pdev->dev, "Stage08A: OCMEM allocation %s\\n",
			 a3xx_gpu->ocmem.hdl ? "present" : "missing");
'''
    return once(s,a,a+'''		if (of_machine_is_compatible("lg,dory") && !a3xx_gpu->ocmem.hdl) {
			ret = -ENODEV;
			goto fail;
		}
''') if '#include <linux/of.h>' in s else once(s,a,a+'''		if (!a3xx_gpu->ocmem.hdl) {
			ret = -ENODEV;
			goto fail;
		}
''')
# Dory-only kernel; retain the proven OCMEM supplier check.
edit("adreno/a3xx_gpu.c",a3xx)
def adreno(s):
    return once(s,'Stage08A: initialized GPU published for metadata queries',
                   'Stage08B: initialized GPU published with upstream MSM ABI')
edit("adreno/adreno_device.c",adreno)
Path("out/stage08b-abi.diff").write_text("".join(diff))
print("08B/C: upstream MSM ioctl table restored; OCMEM mandatory in Dory A3xx build.")
