from pathlib import Path
import hashlib,json,subprocess
out=Path("out")
old=out/"kali-dory-stage06-emmc-ro-NOT-FOR-FLASH.img"
new=out/"kali-dory-stage08d1-display-probe-NOT-FOR-FLASH.img"
p=out/"boot-report.json"
r=json.loads(p.read_text())
assert hashlib.sha256(old.read_bytes()).hexdigest()==r["sha256"]
# Earlier headless finalizers intentionally reject an enabled MDSS parent.
# Validate the actual compiled DTB instead of changing those historical stages.
dtb="linux-6.18/arch/arm/boot/dts/qcom/qcom-apq8026-lg-dory.dtb"
def get(node,prop):
    return subprocess.check_output(["fdtget",dtb,node,prop],text=True).strip()
mdss="/soc/display-subsystem@fd900000"
assert get(mdss,"status")=="okay"
assert get(mdss+"/display-controller@fd900000","status")=="disabled"
assert get(mdss+"/dsi@fd922800","status")=="disabled"
assert get(mdss+"/phy@fd922a00","status")=="okay"
assert get("/soc/gpu@fdb00000","status")=="okay"
assert get("/soc/gpu@fdb00000","iommus")
assert (out/"stage07d-arm-dma.diff").is_file()
assert (out/"stage08b-abi.diff").is_file()
old.rename(new)
r.update(stage="08D1",image=new.name,display_enabled=False,arm_dma_handover=True,userspace_gpu_submission=True,mdss_parent_enabled=True,dsi_phy_enabled=True,
         mdp_scanout_enabled=False,dsi_host_enabled=False,panel_enabled=False,
         display_iommu_enabled=False,hardware_verified=False,gpu_acceleration_verified=False)
p.write_text(json.dumps(r,indent=2)+"\n")
(out/"README.txt").write_text("08D1: MDSS parent and DSI PHY clock-provider registration only. No display DMA, panel init or backlight. LG logo or dark screen expected. Preserve Stage08BC GPU, authenticated USB ADB, RAM-only boot and read-only eMMC. Do not flash. Transfer dory-display-probe.sh and run once. GPU regression optional after stock firmware transfer. Display IOMMU secure contexts remain disabled. Power and thermal warnings unresolved. CI and real hardware validation required.\n")
