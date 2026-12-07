from pathlib import Path
import hashlib,json
out=Path("out")
old=out/"kali-dory-stage08a-drm-metadata-NOT-FOR-FLASH.img"
new=out/"kali-dory-stage08bc-gpu-NOT-FOR-FLASH.img"
p=out/"boot-report.json"
r=json.loads(p.read_text())
assert hashlib.sha256(old.read_bytes()).hexdigest()==r["sha256"]
assert r["display_enabled"] is False and r["arm_dma_handover"] is True
old.rename(new)
r.update(stage="08BC",image=new.name,metadata_only=False,
         one_shot_hardware_init=False,userspace_gpu_submission=True,
         mesa_installed=False,squashfs_supported=True,hardware_verified=False,
         gpu_acceleration_verified=False)
p.write_text(json.dumps(r,indent=2)+"\n")
(out/"README.txt").write_text("08B/C shared test kernel. Authenticated USB ADB, RAM boot only, eMMC read-only, no LCD, stock clocks/voltages. Full upstream MSM UAPI restored. Transfer stock firmware and run metadata then dory-gpu-write ONCE. Stop on failure, timeout, fault or unusual heating; reboot to retry. No benchmarks. Stage08C is separate read-only RAM SquashFS, and must run only after the GPU-write probe passes in this boot. Power/thermal warnings unresolved. Not hardware verified.\n")
