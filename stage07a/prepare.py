#!/usr/bin/env python3
"""Stage 07A: headless Adreno diagnostic; do not guess an IOMMU or panel wiring."""
from pathlib import Path
p=Path("linux-6.18/arch/arm/boot/dts/qcom/qcom-apq8026-lg-dory.dts")
s=p.read_text()
assert '&gpu {\n\tstatus = "disabled";\n};' in s
assert '&mdss {\n\tstatus = "disabled";\n};' in s
s=s.replace('&gpu {\n\tstatus = "disabled";\n};','&gpu {\n\tstatus = "okay";\n};')
p.write_text(s)
p=Path("linux-6.18/drivers/gpu/drm/msm/msm_drv.c")
s=p.read_text()
assert s.count("static bool separate_gpu_kms;")==1
s=s.replace("static bool separate_gpu_kms;","static bool separate_gpu_kms = true; /* Dory headless diagnostic */")
p.write_text(s)
# A missing IOMMU must not be replaced by guessed DMA addresses or identity maps.
# The normal MSM driver's error handling is retained.
print("GPU enabled in standalone mode; MDSS, DSI panel, WLAN and ADSP remain disabled.")
