#!/usr/bin/env python3
"""Modify only init and add two scripts to the verified authorized ramdisk."""
from pathlib import Path
import gzip,hashlib,json,struct,stat
out=Path("out")
report=json.loads((out/"boot-report.json").read_text())
old=out/"kali-dory-stage09a-userdata-guard-NOT-FOR-FLASH.img"
new=out/"kali-dory-stage09c-thermal-NOT-FOR-FLASH.img"
def sha(b): return hashlib.sha256(b).hexdigest()
def pad(b,n): return b+b"\0"*(-len(b)%n)
def ident(k,r):
    h=hashlib.sha1()
    for b in (k,r,b""):
        h.update(b);h.update(struct.pack("<I",len(b)))
    return h.digest()
b=old.read_bytes()
assert sha(b)==report["sha256"] and b[:8]==b"ANDROID!"
ks,ka,rs,ra,ss,sa,ta,page,dt,unused=struct.unpack_from("<10I",b,8)
assert (ka,ra,sa,ta,page,ss,dt,unused)==(0x8000,0x2000000,0xf00000,0x1e00000,2048,0,0,0)
off=page+((ks+2047)&~2047)
k=b[page:page+ks];r=b[off:off+rs]
assert len(b)==off+((rs+2047)&~2047)
assert b[576:596]==ident(k,r)
assert sha(r)=="a8325cb35879f1ef06440515373643c109d72c9b93430805c07ce2c3ba833e5f"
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
orig=entries["init"][2].decode()
def once(s,a,b):
    assert s.count(a)==1,repr(a)
    return s.replace(a,b,1)
init=orig.replace("/bin/busybox reboot -f","/bin/busybox poweroff -f")
assert init!=orig and "/bin/busybox reboot -f" not in init
anchor="mount -t tmpfs tmpfs /run || early_fail\n"
init=once(init,anchor,anchor+'''
# Thermal guard starts before USB. No storage mounted.
 /bin/busybox sh /dory-thermal-guard.sh &
thermal_pid=$!
''')
anchor='while :; do\n    kill -0 "$pid" 2>/dev/null || fail adbd-exit-after-bind 200'
init=once(init,anchor,'''while :; do
    kill -0 "$thermal_pid" 2>/dev/null || { log "thermal guard exited"; /bin/busybox poweroff -f; forever; }
    kill -0 "$pid" 2>/dev/null || fail adbd-exit-after-bind 200''')
(out/"stage09c-init.sh").write_text(init)
files={"dory-thermal-guard.sh":Path("stage09c/thermal-guard.sh").read_bytes(),
       "dory-thermal-diagnose.sh":Path("stage09c/diagnose.sh").read_bytes()}
assert not (set(files)&set(entries))
# Preserve every existing CPIO field except init filesize; unique inode for new files.
ino=max(x[0][0] for x in entries.values())+1
archive=bytearray()
for name,(f,n,data) in entries.items():
    if name=="init": data=init.encode()
    if name=="TRAILER!!!":
        for fn,body in files.items():
            fields=[ino,stat.S_IFREG|0o755,0,0,1,0,len(body),0,0,0,0,len(fn)+1,0]
            archive+=record(fields,fn.encode()+b"\0",body)
            ino+=1
    archive+=record(f,n,data)
archive=pad(bytes(archive),512)
after=parse(archive)
assert set(after)==set(entries)|set(files)
for name in entries:
    if name!="init": assert entries[name]==after[name],name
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
old.unlink()
report.update(stage="09C1",image=new.name,sha256=sha(image),image_bytes=len(image),
    ramdisk_bytes=len(ram),ramdisk_sha256=sha(ram),thermal_monitor=True,
    default_cpu_cap_khz=300000,critical_temp_millic=60000,
    gpu_unchanged=True,hardware_verified=False,thermal_verified=False,
    userdata_automount=False,storage_write_verified=False)
(out/"boot-report.json").write_text(json.dumps(report,indent=2)+"\n")
(out/"README.txt").write_text("09C1 THERMAL DIAGNOSTIC. Do not boot a hot/swollen/damaged watch. RAM boot only, do not wear while testing. GPU unchanged; do not open GPU or run load tests. Default powersave and 300MHz cap; six TSENS readings required, missing sensors/policy cause shutdown after bounded grace. Kernel critical trips at 60C are experimental and do not ensure battery or case safety. USB recovery and rootfs automount not yet implemented. Userdata preserved and default RO. Thermal and poweroff hardware behavior unverified. Use /bin/busybox sh /dory-thermal-diagnose.sh immediately after ADB connects. Stop on any unexpected heating.\n")
print(json.dumps(report,indent=2))
