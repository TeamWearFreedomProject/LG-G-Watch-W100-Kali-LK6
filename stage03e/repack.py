#!/usr/bin/env python3
"""Repackage the known Dory header and diagnostic ramdisk with Stage 03E kernel."""
import gzip, hashlib, json, pathlib, struct
P = pathlib.Path
old = P("input/kali-dory-stage01-diagnostic-boot.img").read_bytes()
assert old[:8] == b"ANDROID!"
ks, ka, rs, ra, ss, sa, ta, page, dt, unused = struct.unpack_from("<10I", old, 8)
assert (ka, ra, ta, page, ss, dt, unused) == (0x8000, 0x2000000, 0x1e00000, 2048, 0, 0, 0)
def padded(n):
    return (n + page - 1) // page * page
def pad(b):
    return b.ljust(padded(len(b)), b"\0")
def legacy_id(k, r):
    h = hashlib.sha1()
    for b in (k, r, b""):
        h.update(b)
        h.update(struct.pack("<I", len(b)))
    return h.digest()
old_k = old[page:page+ks]
off = page + padded(ks)
old_r = old[off:off+rs]
assert old[576:596] == legacy_id(old_k, old_r)
raw = gzip.decompress(old_r)
pos = 0
new = bytearray()
found = 0
while True:
    h = raw[pos:pos+110]
    assert h[:6] == b"070701"
    f = [int(h[6+i*8:14+i*8],16) for i in range(13)]
    n, size = f[11], f[6]
    name = raw[pos+110:pos+110+n]
    assert name.endswith(b"\0")
    start = (pos+110+n+3)&~3
    data = raw[start:start+size]
    pos = (start+size+3)&~3
    if name in (b"init\0",b"./init\0"):
        data = P("stage03e/init").read_bytes()
        f[6] = len(data)
        found += 1
    new += b"070701"+b"".join(f"{v:08x}".encode() for v in f)+name
    new += b"\0"*(-len(new)%4)
    new += data
    new += b"\0"*(-len(new)%4)
    if name == b"TRAILER!!!\0":
        break
assert found == 1
new += b"\0"*(-len(new)%512)
r = gzip.compress(new, compresslevel=9, mtime=0)
z = P("linux-6.18/arch/arm/boot/zImage").read_bytes()
dtb = P("linux-6.18/arch/arm/boot/dts/qcom/qcom-apq8026-lg-dory.dtb").read_bytes()
magic, start, end = struct.unpack_from("<III",z,36)
assert magic == 0x016f2818 and end-start == len(z) and len(z)%4 == 0
assert struct.unpack_from(">II",dtb) == (0xd00dfeed,len(dtb))
k = z + dtb
assert ka+len(k)<ta and ra+len(r)<0x2f00000
symbols = {}
for line in P("linux-6.18/System.map").read_text().splitlines():
    a = line.split()
    if len(a)==3 and a[2] in ("_text","_stext","_end"):
        symbols[a[2]] = int(a[0],16)
expanded = symbols["_end"]-symbols.get("_text",symbols.get("_stext"))
assert 0<expanded<ta-ka
header = bytearray(old[:page])
struct.pack_into("<I",header,8,len(k))
struct.pack_into("<I",header,16,len(r))
header[576:608]=legacy_id(k,r).ljust(32,b"\0")
image = bytes(header)+pad(k)+pad(r)
assert len(image)<=22*1024*1024
assert gzip.decompress(image[page+padded(len(k)):page+padded(len(k))+len(r)])==new
assert image[576:596]==legacy_id(k,r)
out = P("out")
out.mkdir(exist_ok=True)
path=out/"kali-dory-stage03e-pmic-usb-NOT-FOR-FLASH.img"
path.write_bytes(image)
(out/"boot-report.json").write_text(json.dumps({"kernel_bytes":len(k),"ramdisk_bytes":len(r),"image_bytes":len(image),"sha256":hashlib.sha256(image).hexdigest(),"hardware_verified":False,"charger_driver_enabled":False,"adb_enabled":False},indent=2)+"\n")
(out/"README.txt").write_text("RAM boot only. No flashing. New Linux 6.18 kernel and DTB with PMIC read-only presence monitor; no charger configuration. ECM enumeration probe, no IP or ADB. Times after init mounts: 15 basic mounts, 25 configfs, 40 no provider, 60 PMIC reads failed, 85 UDC missing, 105 gadget setup, 125 bind, 150 no USBIN presence observed, 180 USBIN present but not configured, 210 configured, 240 watchdog. Measure from fastboot Finished, keep cradle connected. Hardware untested.\n")
print((out/"boot-report.json").read_text())
