from pathlib import Path
import hashlib,json
out=Path("out")
old=out/"kali-dory-stage07d-gpu-domain-NOT-FOR-FLASH.img"
new=out/"kali-dory-stage07e-ocmem-fw-diag-NOT-FOR-FLASH.img"
p=out/"boot-report.json"
r=json.loads(p.read_text())
assert hashlib.sha256(old.read_bytes()).hexdigest()==r["sha256"]
assert r["display_enabled"] is False
assert r["gpu_iommu_description_present"] is True
assert r["arm_dma_handover"] is True
old.rename(new)
r.update(stage="07E",image=new.name,ocmem_rpm_clock_registered_in_source=True,firmware_only_gate=True,firmware_embedded=False,hardware_verified=False,gpu_acceleration_verified=False)
p.write_text(json.dumps(r,indent=2)+"\n")
(out/"README.txt").write_text("Stage 07E: OCMEM RPM clock registration and firmware-only diagnostic. RAM boot only, no flash or storage mounts. Authenticated ADB and read-only eMMC inherited; use /run/stage04.keep. No new voltage values, no overclock, no display, no GPU command submission. Firmware NOT embedded; use the two matching files from your own stock firmware backup in /lib/firmware/qcom on the RAM filesystem. Explicit render-node open requests firmware but returns before runtime PM and hardware start. OCMEM provider and clock behavior remain unverified on hardware.\n")
(out/"firmware-SHA256SUMS.txt").write_text("e4ee76b287961f56e6a606ed5baf7127d9fd9a0d421b516af32fa655f1fdb5de  a330_pfp.fw\n2057bff39ad2ab0b4d4ad755c52bf9d0c139293aa823bde992094ce27304b000  a330_pm4.fw\n")
