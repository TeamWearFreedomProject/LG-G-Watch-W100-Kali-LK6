from pathlib import Path
import json
out=Path("out")
old=out/"kali-dory-stage07a-headless-drm-NOT-FOR-FLASH.img"
new=out/"kali-dory-stage07b-gpu-vm-diag-NOT-FOR-FLASH.img"
old.rename(new)
p=out/"boot-report.json"
r=json.loads(p.read_text())
r.update(stage="07B",image=new.name,devfreq_enabled=True,gpu_vm_diagnostics=True)
p.write_text(json.dumps(r,indent=2)+"\n")
(out/"README.txt").write_text("Stage 07B: devfreq enabled and exact GPU VM errors logged. RAM boot only; authenticated ADB and read-only eMMC inherited. No GPU IOMMU mapping added, no new voltage/clock values, no firmware or display activation. GPU failure still expected. Collect dmesg | grep -Ei 'Stage07B|adreno|iommu|devfreq|ocmem'. Hardware untested. /run/stage04.keep remains the watchdog marker.\n")
