#!/usr/bin/env python3
"""Finalize the diagnostic image without changing its authenticated ramdisk."""
from pathlib import Path
import hashlib
import json
import re
out=Path("out")
old=out/"kali-dory-stage06-emmc-ro-NOT-FOR-FLASH.img"
new=out/"kali-dory-stage07a-headless-drm-NOT-FOR-FLASH.img"
report=json.loads((out/"boot-report.json").read_text())
assert hashlib.sha256(old.read_bytes()).hexdigest()==report["sha256"]
dts=(out/"dory-stage03e-decoded.dts").read_text()
gpu=re.search(r'gpu@fdb00000\s*\{([^}]+)',dts).group(1)
mdss=re.search(r'display-subsystem@fd900000\s*\{([^}]+)',dts).group(1)
assert 'qcom,adreno-305.18' in gpu and 'status = "okay";' in gpu
assert 'status = "disabled";' in mdss
old.rename(new)
report.update(stage="07A",image=new.name,display_enabled=False,
              standalone_gpu_probe=True,hardware_verified=False,
              gpu_iommu_description_present="iommus =" in gpu,
              gpu_acceleration_verified=False)
(out/"boot-report.json").write_text(json.dumps(report,indent=2)+"\n")
(out/"README.txt").write_text(
    "Stage 07A: headless DRM diagnostic, not a working graphics release. "
    "RAM boot only on the separate test watch; no flash or storage mounts. "
    "Stage 06 read-only eMMC and Stage 04 authenticated ADB preserved. "
    "Use the same authorized host; the watchdog marker is /run/stage04.keep. "
    "The mainline MSM8226 GPU node lacks an IOMMU mapping, so DRM probe failure "
    "is expected until the legacy IOMMU wiring and driver are verified. "
    "No panel, DSI or framebuffer output enabled. No GPU firmware embedded. "
    "The stock-reference directory contains original source evidence for later work. "
    "Do not substitute guessed DMA mappings. Collect dmesg and /sys/class/drm.\n")
print(json.dumps(report,indent=2))
