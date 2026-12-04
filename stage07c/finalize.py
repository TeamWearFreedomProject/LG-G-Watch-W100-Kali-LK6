from pathlib import Path
import json
import hashlib
import re
out=Path("out")
old=out/"kali-dory-stage07b-gpu-vm-diag-NOT-FOR-FLASH.img"
new=out/"kali-dory-stage07c-gpu-iommu-NOT-FOR-FLASH.img"
p=out/"boot-report.json"
r=json.loads(p.read_text())
assert hashlib.sha256(old.read_bytes()).hexdigest()==r["sha256"]
dts=(out/"dory-stage03e-decoded.dts").read_text()
iommu=re.search(r'iommu@fdb10000\s*\{(.*?)iommu-ctx@',dts,re.S).group(1)
assert 'qcom,msm8226-gpu-iommu' in iommu
assert 'reg = <0xfdb10000 0x2600>;' in iommu
phandle=re.search(r'phandle = <(0x[0-9a-f]+)>;',iommu).group(1)
gpu=re.search(r'gpu@fdb00000\s*\{([^}]+)',dts).group(1)
assert re.search(r'iommus = <'+re.escape(phandle)+r' 0x00>;',gpu)
assert 'status = "okay";' in gpu
assert r["display_enabled"] is False
new.write_bytes(old.read_bytes())
old.unlink()
r.update(stage="07C",image=new.name,gpu_iommu_description_present=True,
         upstream_common_patches="20260809-msm8974-iommu-upstream-v1 patches 02-10",
         experimental_msm8226_instance=True,hardware_verified=False,gpu_acceleration_verified=False)
p.write_text(json.dumps(r,indent=2)+"\n")
(out/"README.txt").write_text("Stage 07C experimental GPU IOMMU candidate. RAM boot only on the test watch, no flash or storage mounts. Authenticated USB ADB and read-only eMMC inherited. Use /run/stage04.keep. IOMMU addresses/context IRQs and MSM8226-specific BFB values checked against pinned downstream source during build. Common upstream patch application and build must pass. Hardware initialization, CX/GX power sequencing, OCMEM, firmware and display remain unverified. No GPU load tests yet. Capture dmesg and /sys/class/iommu, /sys/class/drm.\n")
print(json.dumps(r,indent=2))
