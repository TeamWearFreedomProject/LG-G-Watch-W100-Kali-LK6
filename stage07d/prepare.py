#!/usr/bin/env python3
"""Stage 07D: ARM32 DMA ownership handover, preserving IOMMU translation.

Based on Dmitry Baryshkov's upstream commit
140b13475302601368c0cf4e193e66126a49feb3 (GPL-2.0 kernel code),
reviewed for stable 6.18:
https://lists.openwall.net/linux-kernel/2026/10/19/1867
Companion DMA teardown ordering:
https://lists.openwall.net/linux-kernel/2026/07/30/1551
"""
from pathlib import Path
import difflib
base=Path("linux-6.18")
changes=[]
def edit(path, replacements):
    p=base/path
    old=p.read_text()
    s=old
    for a,b in replacements:
        assert s.count(a)==1, (path,a)
        s=s.replace(a,b,1)
    changes.extend(difflib.unified_diff(old.splitlines(True),s.splitlines(True),
                   fromfile="a/"+path,tofile="b/"+path))
    p.write_text(s)

# Restore direct DMA operations before the architecture mapping is released.
edit("arch/arm/mm/dma-mapping.c", [
    ("\tiommu_detach_device(mapping->domain, dev);\n\tkref_put(&mapping->kref, release_iommu_mapping);\n\tto_dma_iommu_mapping(dev) = NULL;\n\tset_dma_ops(dev, NULL);",
     "\tset_dma_ops(dev, NULL);\n\tiommu_detach_device(mapping->domain, dev);\n\tkref_put(&mapping->kref, release_iommu_mapping);\n\tto_dma_iommu_mapping(dev) = NULL;")
])
# The MSM DRM driver creates and owns its own translated domain.
# Release only the architecture-owned DMA mapping, before installing that domain.
edit("drivers/gpu/drm/msm/msm_iommu.c", [
    ('#include <linux/kmemleak.h>\n',
     '#include <linux/kmemleak.h>\n#ifdef CONFIG_ARM_DMA_USE_IOMMU\n#include <asm/dma-iommu.h>\n#endif\n'),
    ("\tret = iommu_attach_device(iommu->domain, dev);",
     """#ifdef CONFIG_ARM_DMA_USE_IOMMU
	{
		struct dma_iommu_mapping *arm_mapping = to_dma_iommu_mapping(dev);

		if (arm_mapping) {
			dev_info(dev, "Stage07D: releasing ARM DMA mapping for DRM domain\\n");
			arm_iommu_detach_device(dev);
			arm_iommu_release_mapping(arm_mapping);
		}
	}
#endif
	ret = iommu_attach_device(iommu->domain, dev);
	if (ret)
		dev_err(dev, "Stage07D: DRM domain attach failed: %d\\n", ret);
	else
		dev_info(dev, "Stage07D: DRM domain attached\\n");"""),
    ("\tdomain = iommu_paging_domain_alloc(dev);\n\tif (IS_ERR(domain))\n\t\treturn ERR_CAST(domain);",
     "\tdomain = iommu_paging_domain_alloc(dev);\n\tif (IS_ERR(domain)) {\n\t\tdev_err(dev, \"Stage07D: domain allocation failed: %ld\\n\", PTR_ERR(domain));\n\t\treturn ERR_CAST(domain);\n\t}")
])
Path("out/stage07d-arm-dma.diff").write_text("".join(changes))
print("Stage07D: ARM mapping handover applied, IOMMU translation retained.")
