from pathlib import Path
import hashlib,json
out=Path("out")
old=out/"kali-dory-stage08bc-gpu-NOT-FOR-FLASH.img"
new=out/"kali-dory-stage09a-userdata-guard-NOT-FOR-FLASH.img"
p=out/"boot-report.json"
r=json.loads(p.read_text())
assert hashlib.sha256(old.read_bytes()).hexdigest()==r["sha256"]
assert r["display_enabled"] is False and r["adb_host_auth"] is True
assert (out/"stage09a-storage.diff").is_file()
old.rename(new)
r.update(stage="09A",image=new.name,mmc_block_read_only_policy=False,
         mmc_default_read_only=True,userdata_write_fence=True,
         userdata_start_sector=1268736,userdata_sector_count=6365184,
         raw_mmc_user_ioctl_disabled=True,hardware_verified=False,
         storage_write_verified=False)
p.write_text(json.dumps(r,indent=2)+"\n")
(out/"README.txt").write_text("09A: RAM boot only, authenticated ADB, headless 08BC GPU. Main disk starts read-only. Explicit force_ro toggle can permit only fixed userdata sector range in MMC request path. Raw MMC commands, discard and driver-out requests blocked. Probe toggles in-memory RO then relocks; no sector writes or filesystem mounts. Not an adversarial security boundary. No formatting in 09A. Hardware validation required.\n")
