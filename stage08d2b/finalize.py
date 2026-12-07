from pathlib import Path
import hashlib,json,subprocess
out=Path("out")
old=out/"kali-dory-stage06-emmc-ro-NOT-FOR-FLASH.img"
new=out/"kali-dory-stage08d2b-display-probe-NOT-FOR-FLASH.img"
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
assert get(mdss+"/display-controller@fd900000","status")=="okay"
assert get(mdss+"/display-controller@fd900000","compatible")=="lg,dory-mdp5-diagnostic"
assert get("/soc/iommu@fd928000","compatible")=="lg,dory-display-iommu-diagnostic"
assert get("/soc/iommu@fd928000","qcom,iommu-secure-id")=="1"
assert get("/soc/iommu@fd928000/iommu-ctx@0","compatible")=="qcom,msm-iommu-v1-ns"
assert subprocess.check_output(["fdtget","-l",dtb,"/soc/iommu@fd928000"],text=True).split()==["iommu-ctx@0"]
for node in (mdss,mdss+"/display-controller@fd900000"):
    assert "iommus" not in subprocess.check_output(["fdtget","-p",dtb,node],text=True).split()
assert get(mdss+"/dsi@fd922800","status")=="disabled"
assert get(mdss+"/phy@fd922a00","status")=="okay"
assert get("/soc/gpu@fdb00000","status")=="okay"
assert get("/soc/gpu@fdb00000","iommus")
assert (out/"stage07d-arm-dma.diff").is_file()
assert (out/"stage08b-abi.diff").is_file()
old.rename(new)
r.update(stage="08D2B",image=new.name,display_enabled=False,arm_dma_handover=True,userspace_gpu_submission=True,mdss_parent_enabled=True,dsi_phy_enabled=True,
         mdp_scanout_enabled=False,dsi_host_enabled=False,panel_enabled=False,
         display_iommu_provider_enabled=True,display_iommu_scm_restore_candidate=True,display_iommu_runtime_pm_enabled=True,display_iommu_enabled=False,mdp_revision_probe_enabled=True,hardware_verified=False,gpu_acceleration_verified=False)
p.write_text(json.dumps(r,indent=2)+"\n")
assert (out/"stage08d2b-runtime.diff").is_file()
(out/"README.txt").write_text("08D2B: Display IOMMU runtime PM and standard SCM restore candidate. All DMA clients blocked, KMS/DSI host/panel/backlight disabled. RAM boot only; authenticated ADB and read-only eMMC preserved. Push both dory-display-base.sh and dory-display-probe.sh and run the latter once. Stop on error; no repeat without reboot. Hardware unverified.\n")
