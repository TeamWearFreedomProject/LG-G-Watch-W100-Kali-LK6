from pathlib import Path
import hashlib,json
out=Path("out")
old=out/"kali-dory-stage08bc-gpu-NOT-FOR-FLASH.img"
new=out/"kali-dory-stage08d1-display-probe-NOT-FOR-FLASH.img"
p=out/"boot-report.json"
r=json.loads(p.read_text())
assert hashlib.sha256(old.read_bytes()).hexdigest()==r["sha256"]
assert r["display_enabled"] is False and r["arm_dma_handover"] is True
old.rename(new)
r.update(stage="08D1",image=new.name,mdss_parent_enabled=True,dsi_phy_enabled=True,
         mdp_scanout_enabled=False,dsi_host_enabled=False,panel_enabled=False,
         display_iommu_enabled=False,hardware_verified=False,gpu_acceleration_verified=False)
p.write_text(json.dumps(r,indent=2)+"\n")
(out/"README.txt").write_text("08D1: MDSS parent and DSI PHY clock-provider registration only. No display DMA, panel init or backlight. LG logo or dark screen expected. Preserve Stage08BC GPU, authenticated USB ADB, RAM-only boot and read-only eMMC. Do not flash. Transfer dory-display-probe.sh and run once. GPU regression optional after stock firmware transfer. Display IOMMU secure contexts remain disabled. Power and thermal warnings unresolved. CI and real hardware validation required.\n")
