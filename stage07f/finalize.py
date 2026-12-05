from pathlib import Path
import hashlib,json
out=Path("out")
old=out/"kali-dory-stage07e-ocmem-fw-diag-NOT-FOR-FLASH.img"
new=out/"kali-dory-stage07f-hw-init-NOT-FOR-FLASH.img"
p=out/"boot-report.json"
r=json.loads(p.read_text())
assert hashlib.sha256(old.read_bytes()).hexdigest()==r["sha256"]
assert r["display_enabled"] is False and r["arm_dma_handover"] is True
old.rename(new)
r.update(stage="07F",image=new.name,firmware_only_gate=False,
         one_shot_hardware_init=True,userspace_gpu_submission=False,
         clock_range_check_hz=[19000000,450000000],hardware_verified=False,
         gpu_acceleration_verified=False)
p.write_text(json.dumps(r,indent=2)+"\n")
(out/"README.txt").write_text("Stage 07F: one-shot hardware initialization on explicit render-node open after verified stock firmware transfer. RAM boot only. No flash, no storage mounts, no voltage changes or overclock. Authenticated ADB, read-only eMMC and disabled display inherited. Keep watchdog marker /run/stage04.keep. GPU initialization runs the stock internal micro-engine ring test, then requests runtime suspend; userspace submission remains blocked. Reboot before retry. GPU power and thermal warnings remain unresolved. Do not run repeated or sustained GPU load tests. Collect dmesg. Hardware unverified.\n")
