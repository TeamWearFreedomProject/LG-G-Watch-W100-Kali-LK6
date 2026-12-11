#!/usr/bin/env python3
"""09C3D: append a read-only verifier to the exact tested 09C3C image."""
from pathlib import Path
import gzip,hashlib,json,struct,stat
out=Path("out")
out.mkdir(exist_ok=True)
report=json.loads(Path("input/boot-report.json").read_text())
old=Path("input/kali-dory-stage09c3c-NOT-FOR-FLASH.img")
new=out/"kali-dory-stage09c3d-NOT-FOR-FLASH.img"
def sha(b): return hashlib.sha256(b).hexdigest()
def pad(b,n): return b+b"\0"*(-len(b)%n)
def ident(k,r):
    h=hashlib.sha1()
    for b in (k,r,b""):
        h.update(b);h.update(struct.pack("<I",len(b)))
    return h.digest()
b=old.read_bytes()
assert sha(b)==report["sha256"]=="34b2d369a58cd4f343a4d200295147e2ec79e71aae3f1823454721f69eac1efb" and b[:8]==b"ANDROID!"
ks,ka,rs,ra,ss,sa,ta,page,dt,unused=struct.unpack_from("<10I",b,8)
assert (ka,ra,sa,ta,page,ss,dt,unused)==(0x8000,0x2000000,0xf00000,0x1e00000,2048,0,0,0)
off=page+((ks+2047)&~2047)
k=b[page:page+ks];r=b[off:off+rs]
assert len(b)==off+((rs+2047)&~2047)
assert b[576:596]==ident(k,r)
assert sha(k)==report["kernel_dtb_sha256"]=="e1f8719c01093de00a354ef7f0e677512cad9c828ac7cc99d95ad3fb640d0684"
assert sha(r)=="70acc9dd5ac5181d08fe5467f00b464676d0c7692c7aad5f13658447934c015c"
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
name="dory-kali-verify.sh"
body=Path("stage09c3d/verify.sh").read_bytes()
assert name not in entries
assert b'sleep 80' in entries["init"][2] and b'sleep 10' in entries["init"][2]
ino=max(x[0][0] for x in entries.values())+1
archive=bytearray()
for n,(f,nbytes,data) in entries.items():
    if n=="TRAILER!!!":
        fields=[ino,stat.S_IFREG|0o755,0,0,1,0,len(body),0,0,0,0,len(name)+1,0]
        archive+=record(fields,name.encode()+b"\0",body)
    archive+=record(f,nbytes,data)
archive=pad(bytes(archive),512)
after=parse(archive)
assert set(after)==set(entries)|{name}
for n in entries:
    assert entries[n]==after[n],n
assert after[name][2]==body
assert after["init"]==entries["init"]
assert after["adb_keys"]==entries["adb_keys"]
assert after["usr/bin/adbd"]==entries["usr/bin/adbd"]
assert after["dory-thermal-guard.sh"]==entries["dory-thermal-guard.sh"]
ram=gzip.compress(archive,compresslevel=9,mtime=0)
assert 0x8000+len(k)<0x1e00000 and 0x2000000+len(ram)<0x2f00000
header=bytearray(b[:page]);struct.pack_into("<I",header,16,len(ram))
header[576:608]=ident(k,ram).ljust(32,b"\0")
image=bytes(header)+pad(k,2048)+pad(ram,2048)
assert len(image)<=22*1024*1024
new.write_bytes(image)
assert gzip.decompress(image[off:off+len(ram)])==archive
assert image[page:page+ks]==k
report.update(stage="09C3D",base_run=48682724450,kernel_reused=True,session_limit_seconds=90,shutdown_warning_seconds=10,readonly_verifier=True,persistence_verified=False,experimental_dynamic_cap_khz=384000,image=new.name,sha256=sha(image),image_bytes=len(image),
    ramdisk_bytes=len(ram),ramdisk_sha256=sha(ram),thermal_monitor=True,
    default_cpu_cap_khz=300000,critical_temp_millic=60000,
    gpu_unchanged=True,hardware_verified=False,thermal_verified=False,
    userdata_automount=False,storage_write_verified=False)
(out/"boot-report.json").write_text(json.dumps(report,indent=2)+"\n")
(out/"README.txt").write_text("09C3D RAM ONLY. Same 09C3C kernel, DTB, init, thermal guard and authenticated ADB. 90-second shutdown unchanged. Invoke /bin/busybox sh /dory-kali-verify.sh promptly after ADB connects. Userdata geometry and read-only checks, ext4 ro,noload,nodev,nosuid, existing marker, armhf dpkg and apt version only; unmount and verify read-only again. No automatic mounts, repair, erase, flash, package update, GPU workload, or network. Stop if heating; do not test hot/damaged hardware. Persistence and hardware results not verified until actual test.\n")
print(json.dumps(report,indent=2))
