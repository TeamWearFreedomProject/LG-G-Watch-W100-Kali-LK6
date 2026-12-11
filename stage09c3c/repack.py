#!/usr/bin/env python3
"""09C3C: exact 09C3B kernel, bounded shutdown timing experiment."""
from pathlib import Path
import gzip,hashlib,json,struct,stat
out=Path("out")
out.mkdir(exist_ok=True)
report=json.loads(Path("input/boot-report.json").read_text())
old=Path("input/kali-dory-stage09c3b-crash-NOT-FOR-FLASH.img")
new=out/"kali-dory-stage09c3c-NOT-FOR-FLASH.img"
def sha(b): return hashlib.sha256(b).hexdigest()
def pad(b,n): return b+b"\0"*(-len(b)%n)
def ident(k,r):
    h=hashlib.sha1()
    for b in (k,r,b""):
        h.update(b);h.update(struct.pack("<I",len(b)))
    return h.digest()
b=old.read_bytes()
assert sha(b)==report["sha256"]=="7c2fb6d943919f92650b3b5a2c1819a3d051e8640e763b88740932a13c56b925" and b[:8]==b"ANDROID!"
ks,ka,rs,ra,ss,sa,ta,page,dt,unused=struct.unpack_from("<10I",b,8)
assert (ka,ra,sa,ta,page,ss,dt,unused)==(0x8000,0x2000000,0xf00000,0x1e00000,2048,0,0,0)
off=page+((ks+2047)&~2047)
k=b[page:page+ks];r=b[off:off+rs]
assert len(b)==off+((rs+2047)&~2047)
assert b[576:596]==ident(k,r)
assert sha(k)==report["kernel_dtb_sha256"]=="e1f8719c01093de00a354ef7f0e677512cad9c828ac7cc99d95ad3fb640d0684"
assert sha(r)=="28b5ce53f933a446e88e8ac5d96eef92b7efabaea5897c9f7de798eecce588a2"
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
init=entries["init"][2].decode()
def once(s,a,b):
    assert s.count(a)==1,repr(a)
    return s.replace(a,b,1)
init=once(init,"180-second session limit","90-second session limit (09C3C)")
init=once(init,'    "$B" sleep 180\n', '''    "$B" sleep 80
    printf '%s\\n' 'Stage09C3C: SESSION_LIMIT_PENDING 10 seconds' > /dev/kmsg
    printf '%s\\n' SESSION_LIMIT_PENDING > /run/stage09c3c-event
    "$B" sleep 10
    printf '%s\\n' SESSION_LIMIT_REACHED > /run/stage09c3c-event
''')
init=once(init,'Stage09C3B: SESSION_LIMIT intentional poweroff','Stage09C3C: SESSION_LIMIT intentional poweroff')
(out/"stage09c3c-init.sh").write_text(init)
diag=entries["dory-thermal-diagnose.sh"][2]+Path("stage09c3c/power-readonly.sh").read_bytes()
files={"init":init.encode(),"dory-thermal-diagnose.sh":diag}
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
assert after["dory-thermal-guard.sh"]==entries["dory-thermal-guard.sh"]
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
report.update(stage="09C3C",base_run=48460905046,kernel_reused=True,session_limit_seconds=90,shutdown_warning_seconds=10,experimental_dynamic_cap_khz=384000,image=new.name,sha256=sha(image),image_bytes=len(image),
    ramdisk_bytes=len(ram),ramdisk_sha256=sha(ram),thermal_monitor=True,
    default_cpu_cap_khz=300000,critical_temp_millic=60000,
    gpu_unchanged=True,hardware_verified=False,thermal_verified=False,
    userdata_automount=False,storage_write_verified=False)
(out/"boot-report.json").write_text(json.dumps(report,indent=2)+"\n")
(out/"README.txt").write_text("09C3C RAM ONLY. Same verified 09C3B kernel/DTB, authenticated ADB and thermal guard. Intentional poweroff after 90 seconds from init timer start, with 10-second warning. No change to reset/SCM/watchdog/charger registers, no GPU workload, no eMMC writes or mounts. Passive power supply and IIO discovery only. Host capture observes transition to EDL/Fastboot; hardware outcome and battery safety unverified. Stop immediately if unexpected heating, do not wear or test hot/damaged hardware. Do not extend runtime or enable dynamic clock mode.\n")
print(json.dumps(report,indent=2))
