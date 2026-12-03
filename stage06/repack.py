#!/usr/bin/env python3
"""Reuse the exact Stage 04 authenticated ramdisk with the Stage 06 kernel."""
import hashlib, json, struct, gzip
from pathlib import Path

def sha(b): return hashlib.sha256(b).hexdigest()
def padlen(n): return (n+2047)&~2047
def pad(b): return b.ljust(padlen(len(b)),b"\0")
def legacy_id(k,r):
    h=hashlib.sha1()
    for b in (k,r,b""):
        h.update(b)
        h.update(struct.pack("<I",len(b)))
    return h.digest()
def split(p,expected):
    b=Path(p).read_bytes()
    assert sha(b)==expected and b[:8]==b"ANDROID!"
    ks,ka,rs,ra,ss,sa,ta,page,dt,unused=struct.unpack_from("<10I",b,8)
    assert (ka,ra,sa,ta,page,ss,dt,unused)==(0x8000,0x2000000,0xf00000,0x1e00000,2048,0,0,0)
    off=page+padlen(ks)
    k,r=b[page:page+ks],b[off:off+rs]
    assert len(k)==ks and len(r)==rs and len(b)==off+padlen(rs)
    assert b[576:596]==legacy_id(k,r)
    magic,start,end=struct.unpack_from("<III",k,36)
    assert magic==0x016f2818 and end>start
    d=k[end-start:]
    assert struct.unpack_from(">II",d)==(0xd00dfeed,len(d))
    return b[:page],k,r
out=Path("out")
report=json.loads((out/"boot-report.json").read_text())
h,k,_=split(out/"kali-dory-stage03e-pmic-usb-NOT-FOR-FLASH.img",report["sha256"])
_,_,r=split("input/auth/kali-dory-stage04-usb-adb-NOT-FOR-FLASH.img","5743806014e285de69562f58c8533e142f931b9a3d1d0ab119097bb468b0d14e")
assert 0x8000+len(k)<0x1e00000 and 0x2000000+len(r)<0x2f00000
assert gzip.decompress(r)
h=bytearray(h)
struct.pack_into("<I",h,16,len(r))
h[576:608]=legacy_id(k,r).ljust(32,b"\0")
image=bytes(h)+pad(k)+pad(r)
assert len(image)<=22*1024*1024
name="kali-dory-stage06-emmc-ro-NOT-FOR-FLASH.img"
(out/name).write_bytes(image)
_,k2,r2=split(out/name,sha(image))
assert k2==k and r2==r
(out/"kali-dory-stage03e-pmic-usb-NOT-FOR-FLASH.img").unlink()
report.update(stage="06",sha256=sha(image),image_bytes=len(image),ramdisk_bytes=len(r),kernel_dtb_sha256=sha(k),ramdisk_sha256=sha(r),adb_enabled=True,adb_host_auth=True,mmc_block_read_only_policy=True,raw_mmc_user_ioctl_disabled=True,hardware_verified=False)
(out/"boot-report.json").write_text(json.dumps(report,indent=2)+"\n")
(out/"README.txt").write_text("Stage 06 read-only eMMC diagnostic. RAM boot only, no flashing or mounting partitions. Reuses the exact Stage 04 authorized USB ADB ramdisk and its owner public key. Use the same trusted PC. RNDIS is not exposed by this ramdisk. Verify /proc/partitions and /sys/block/mmcblk*/ro. Do not test writes or attempt to change read-only state. This is a diagnostic kernel policy, not hardware write protection. Hardware untested. Stage 04 watchdog still applies (300 seconds unless /run/stage04.keep exists).\n")
print(json.dumps(report,indent=2))
