from pathlib import Path
import hashlib,json
out=Path("out")
old=out/"kali-dory-stage07f-hw-init-NOT-FOR-FLASH.img"
new=out/"kali-dory-stage08a-drm-metadata-NOT-FOR-FLASH.img"
p=out/"boot-report.json"
r=json.loads(p.read_text())
assert hashlib.sha256(old.read_bytes()).hexdigest()==r["sha256"]
assert r["display_enabled"] is False and r["arm_dma_handover"] is True
old.rename(new)
r.update(stage="08A",image=new.name,metadata_only=True,
         userspace_gpu_submission=False,mesa_installed=False,
         hardware_verified=False,gpu_acceleration_verified=False)
p.write_text(json.dumps(r,indent=2)+"\n")
(out/"README.txt").write_text("Stage 08A: metadata-only MSM DRM probe. RAM boot only, no flash or storage mounts, authenticated ADB and read-only eMMC. Firmware not embedded; transfer verified stock PM4/PFP into /lib/firmware/qcom first. Push dory-drm-info to /tmp and chmod 755 before executing once. Do not run on 07F. No userspace GPU submissions, no sustained rendering. GPU rail/cooling warnings unresolved. Mesa not installed: separate package feasibility audit before adding a graphics rootfs.\n")
