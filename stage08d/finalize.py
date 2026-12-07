from pathlib import Path
import hashlib,json,subprocess
out=Path("out")
old=out/"kali-dory-stage06-emmc-ro-NOT-FOR-FLASH.img"
new=out/"kali-dory-stage08d-integrated-NOT-FOR-FLASH.img"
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
assert get(mdss+"/display-controller@fd900000","compatible")=="qcom,msm8226-mdp5 qcom,mdp5"
assert get("/soc/iommu@fd928000","compatible")=="lg,dory-display-iommu-diagnostic"
assert get("/soc/iommu@fd928000","qcom,iommu-secure-id")=="1"
assert get("/soc/iommu@fd928000/iommu-ctx@0","compatible")=="qcom,msm-iommu-v1-ns"
assert subprocess.check_output(["fdtget","-l",dtb,"/soc/iommu@fd928000"],text=True).split()==["iommu-ctx@0"]
assert "iommus" not in subprocess.check_output(["fdtget","-p",dtb,mdss],text=True).split()
assert get(mdss+"/display-controller@fd900000","iommus")
assert get(mdss+"/dsi@fd922800/panel@0","compatible")=="lg,dory-nt35310"
assert get("/soc/i2c@f9925000/backlight@38","compatible")=="lg,dory-lm3530"
assert get(mdss+"/dsi@fd922800","status")=="okay"
assert get(mdss+"/phy@fd922a00","status")=="okay"
assert get("/soc/gpu@fdb00000","status")=="okay"
assert get("/soc/gpu@fdb00000","iommus")
assert (out/"stage07d-arm-dma.diff").is_file()
assert (out/"stage08b-abi.diff").is_file()
old.rename(new)
r.update(stage="08D",image=new.name,display_enabled=True,arm_dma_handover=True,userspace_gpu_submission=True,mdss_parent_enabled=True,dsi_phy_enabled=True,
         mdp_scanout_enabled=True,dsi_host_enabled=True,panel_enabled=True,backlight_enabled=True,automatic_modeset=False,
         display_iommu_provider_enabled=True,display_iommu_scm_restore_candidate=True,display_iommu_runtime_pm_enabled=True,display_iommu_enabled=True,mdp_revision_probe_enabled=False,hardware_verified=False,gpu_acceleration_verified=False)
p.write_text(json.dumps(r,indent=2)+"\n")
assert (out/"stage08d2b-runtime.diff").is_file()
(out/"README.txt").write_text("08D Integrated experimental KMS and NT35310/LM3530 candidate. RAM boot only; authenticated ADB and read-only eMMC preserved. Run dory-display-probe.sh first, then dory-kms show once for five seconds. Do not proceed on errors or heating. Optional GPU frame test reuses the 08C SquashFS; CPU copy into KMS dumb buffer, not zero-copy. No automatic modeset. Secure context banks excluded. Real display and DMA not yet hardware verified.\n")
