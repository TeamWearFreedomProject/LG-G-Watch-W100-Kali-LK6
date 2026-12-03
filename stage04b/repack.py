#!/usr/bin/env python3
"""Package opt-in RAM-only USB development images; no embedded ADB keys."""
import gzip, hashlib, json, stat, struct
from pathlib import Path

def sha(b): return hashlib.sha256(b).hexdigest()
def padded(n): return (n+2047)&~2047
def pad(b): return b.ljust(padded(len(b)), b"\0")
def legacy_id(k,r):
    h=hashlib.sha1()
    for b in (k,r,b""):
        h.update(b)
        h.update(struct.pack("<I",len(b)))
    return h.digest()
src=Path("input/kernel/kali-dory-stage03e-pmic-usb-NOT-FOR-FLASH.img")
old=src.read_bytes()
report=json.loads((src.parent/"boot-report.json").read_text())
assert sha(old)==report["sha256"]
assert old[:8]==b"ANDROID!"
ks,ka,rs,ra,ss,sa,ta,page,dt,unused=struct.unpack_from("<10I",old,8)
assert (ka,ra,sa,ta,page,ss,dt,unused)==(0x8000,0x2000000,0xf00000,0x1e00000,2048,0,0,0)
k=old[page:page+ks]
off=page+padded(ks)
assert old[576:596]==legacy_id(k,old[off:off+rs])
magic,start,end=struct.unpack_from("<III",k,36)
assert magic==0x016f2818 and end>start
d=k[end-start:]
assert struct.unpack_from(">II",d)==(0xd00dfeed,len(d))
raw=gzip.decompress(Path("input/daemon/stage04b-initramfs.cpio.gz").read_bytes())
pos=0
entries=[]
seen={}
while True:
    h=raw[pos:pos+110]
    assert h[:6]==b"070701"
    f=[int(h[6+i*8:14+i*8],16) for i in range(13)]
    n,size=f[11],f[6]
    name=raw[pos+110:pos+110+n]
    assert name.endswith(b"\0")
    begin=(pos+110+n+3)&~3
    data=raw[begin:begin+size]
    assert len(data)==size
    pos=(begin+size+3)&~3
    path=name[:-1].decode().removeprefix("./")
    assert path not in seen
    seen[path]=(f[1],data)
    if path=="TRAILER!!!":
        trailer=(f,name,data)
        break
    entries.append((f,name,data))
assert not any(raw[pos:])
assert "adb_keys" not in seen and "data/misc/adb/adb_keys" not in seen
assert "stage04b-net" not in seen
assert seen["init"][1]==Path("stage04b/init").read_bytes()
assert stat.S_ISREG(seen["init"][0]) and seen["init"][0]&0o111
adb=seen["usr/bin/adbd"][1]
assert adb[:4]==b"\x7fELF" and struct.unpack_from("<H",adb,18)[0]==40
assert all(p in seen for p in ("bin/busybox","bin/sh","lib/ld-linux-armhf.so.3","etc/os-release"))

def emit(f,name,data):
    f=list(f)
    f[6]=len(data)
    f[11]=len(name)
    b=b"070701"+b"".join(f"{x:08x}".encode() for x in f)+name
    b+=b"\0"*(-len(b)%4)
    b+=data
    return b+b"\0"*(-len(b)%4)

body=b"".join(emit(*e) for e in entries)
out=Path("out")
out.mkdir(exist_ok=True)
results=[]
for mode in ("adb","adb-rndis"):
    archive=body
    if mode=="adb-rndis":
        # Distinct inode, regular marker file, not a link or device.
        archive+=emit([0x7fffffff,stat.S_IFREG|0o600,0,0,1,0,0,0,0,0,0,0,0],b"stage04b-net\0",b"")
    archive+=emit(*trailer)
    archive+=b"\0"*(-len(archive)%512)
    ram=gzip.compress(archive,compresslevel=9,mtime=0)
    assert ka+len(k)<ta and ra+len(ram)<0x2f00000
    header=bytearray(old[:page])
    struct.pack_into("<I",header,16,len(ram))
    header[576:608]=legacy_id(k,ram).ljust(32,b"\0")
    image=bytes(header)+pad(k)+pad(ram)
    assert len(image)<=22*1024*1024
    assert image[page:page+ks]==k
    assert gzip.decompress(image[off:off+len(ram)])==archive
    assert image[576:596]==legacy_id(k,ram)
    name=f"kali-dory-stage04b-{mode}-NOT-FOR-FLASH.img"
    (out/name).write_bytes(image)
    results.append({"image":name,"bytes":len(image),"sha256":sha(image),"kernel_dtb_sha256":sha(k),"adbd_sha256":sha(adb),"host_auth":False,"network_namespace_required":True,"usb_net":mode=="adb-rndis","hardware_verified":False})
(out/"boot-report.json").write_text(json.dumps(results,indent=2)+"\n")
(out/"README.txt").write_text(
    "DEVELOPMENT ONLY: anyone with physical USB access gets root without a key. "
    "Use only with trusted computers on the separate test watch; do not flash. "
    "Original authenticated Stage 04 remains unchanged. "
    "Both images use RAM only and reboot after 300 seconds unless /run/stage04b.keep exists. "
    "The ADB daemon is required to run in a separate network namespace. "
    "RNDIS variant adds 192.168.77.2/24; configure trusted host Ethernet 192.168.77.1/24, no gateway or DNS. "
    "No SSH, TCP ADB, DHCP or forwarding is intentionally started. Windows driver installation may be required. "
    "Failure timing: 115 RNDIS setup, 145 network namespace unavailable, 160 daemon, 190 USB network setup, "
    "other codes as Stage 04. Both modes hardware untested.\n")
print(json.dumps(results,indent=2))
