from pathlib import Path
import json
import hashlib
out=Path("out")
old=out/"kali-dory-stage07c-gpu-iommu-NOT-FOR-FLASH.img"
new=out/"kali-dory-stage07d-gpu-domain-NOT-FOR-FLASH.img"
p=out/"boot-report.json"
r=json.loads(p.read_text())
assert hashlib.sha256(old.read_bytes()).hexdigest()==r["sha256"]
assert r["display_enabled"] is False
assert r["gpu_iommu_description_present"] is True
old.rename(new)
r.update(stage="07D",image=new.name,arm_dma_handover=True,hardware_verified=False,gpu_acceleration_verified=False)
p.write_text(json.dumps(r,indent=2)+"\n")
(out/"README.txt").write_text("Stage 07D: ARM32 DMA ownership handover. Retains translated IOMMU, authenticated USB ADB, read-only eMMC, disabled display. RAM boot only; use /run/stage04.keep. No added firmware, power/clock changes or GPU load tests. Check Stage07D domain attach logs, /dev/dri and IOMMU groups. Hardware not yet verified.\n")
