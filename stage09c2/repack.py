#!/usr/bin/env python3
"""Replace only monitor and diagnostic scripts; reuse exact real-tested Rev.3 kernel."""
from pathlib import Path
import gzip,hashlib,json,struct,stat
out=Path("out")
out.mkdir(exist_ok=True)
report=json.loads(Path("input/boot-report.json").read_text())
old=Path("input/kali-dory-stage09c-thermal-NOT-FOR-FLASH.img")
new=out/"kali-dory-stage09c2-NOT-FOR-FLASH.img"
def sha(b): return hashlib.sha256(b).hexdigest()
def pad(b,n): return b+b"\0"*(-len(b)%n)
def ident(k,r):
    h=hashlib.sha1()
    for b in (k,r,b""):
        h.update(b);h.update(struct.pack("<I",len(b)))
    return h.digest()
b=old.read_bytes()
assert sha(b)==report["sha256"]=="f1fb8c4ccf521603743c9ab8845b8e8cf6f8ce5e7f725a98c82384bbf4892e51" and b[:8]==b"ANDROID!"
ks,ka,rs,ra,ss,sa,ta,page,dt,unused=struct.unpack_from("<10I",b,8)
assert (ka,ra,sa,ta,page,ss,dt,unused)==(0x8000,0x2000000,0xf00000,0x1e00000,2048,0,0,0)
off=page+((ks+2047)&~2047)
k=b[page:page+ks];r=b[off:off+rs]
assert len(b)==off+((rs+2047)&~2047)
assert b[576:596]==ident(k,r)
assert sha(k)==report["kernel_dtb_sha256"]=="d547125127faf054726c1d305a7353c066b7d121eb4b3cf1bd38d1bd804debf0"
assert sha(r)=="2bdabc190675cad9aa0d72b4f34373ac42737aa6be9233009fae52cbdcde9e17"
raw=gzip.decompress(r)
def parse(raw):
    pos=0; entries={}
    while True:
        h=raw[pos:pos+110]; assert h[:6]==b"070701"
        f=[int(h[6+i*8:14+i*8],16) for i in range(13)]
        n=raw[pos+110:pos+110+f[11]]
        assert n.endswith(b"\0")
        start=(pos+110+f[11]+3)&~3
        data=raw[start:start+f[6]]
        assert len(data)==f[6]
        pos=(start+f[6]+3)&~3
        name=n[:-1].decode().removeprefix("./")
        assert name not in entries
        entries[name]=(f,n,data)
        if name=="TRAILER!!!": break
    assert not any(raw[pos:])
    return entries
entries=parse(raw)
def record(f,n,data):
    f=list(f);f[6]=len(data);f[11]=len(n)
    return pad(pad(b"070701"+b"".join(f"{v:08x}".encode() for v in f)+n,4)+data,4)
files={"dory-thermal-guard.sh":Path("stage09c2/thermal-guard.sh").read_bytes(),
       "dory-thermal-diagnose.sh":Path("stage09c2/diagnose.sh").read_bytes()}
assert set(files)<=set(entries)
archive=bytearray()
for name,(f,n,data) in entries.items():
    if name in files:
        assert stat.S_ISREG(f[1]) and f[1]&0o111
        data=files[name]
    archive+=record(f,n,data)
archive=pad(bytes(archive),512)
after=parse(archive)
assert set(after)==set(entries)
for name in entries:
    if name not in files: assert entries[name]==after[name],name
    else: assert after[name][2]==files[name]
assert after["init"]==entries["init"]
assert after["adb_keys"]==entries["adb_keys"]
assert after["usr/bin/adbd"]==entries["usr/bin/adbd"]
ram=gzip.compress(archive,compresslevel=9,mtime=0)
assert 0x8000+len(k)<0x1e00000 and 0x2000000+len(ram)<0x2f00000
header=bytearray(b[:page]);struct.pack_into("<I",header,16,len(ram))
header[576:608]=ident(k,ram).ljust(32,b"\0")
image=bytes(header)+pad(k,2048)+pad(ram,2048)
assert len(image)<=22*1024*1024
new.write_bytes(image)
assert gzip.decompress(image[off:off+len(ram)])==archive
assert image[page:page+ks]==k
report.update(stage="09C2",base_run=48444601864,kernel_reused=True,experimental_dynamic_cap_khz=384000,image=new.name,sha256=sha(image),image_bytes=len(image),
    ramdisk_bytes=len(ram),ramdisk_sha256=sha(ram),thermal_monitor=True,
    default_cpu_cap_khz=300000,critical_temp_millic=60000,
    gpu_unchanged=True,hardware_verified=False,thermal_verified=False,
    userdata_automount=False,storage_write_verified=False)
(out/"boot-report.json").write_text(json.dumps(report,indent=2)+"\n")
(out/"README.txt").write_text("09C2 RAM ONLY. Exact Rev3 kernel/DTB and init/ADB keys unchanged. Corrected sensor counter; default 300MHz; optional bounded 384MHz trial only after stable samples, below 42C, return to 300MHz at 45C. No GPU workload or eMMC changes. 60C emergency threshold unchanged, hardware poweroff and battery safety unverified. Do not boot hot or damaged hardware; stop immediately if heating returns. No rootfs automount or USB recovery yet.\n")
print(json.dumps(report,indent=2))
