#!/usr/bin/env python3
"""Combine the exact successful 03E kernel and 02 ramdisk; replace only /init."""
import base64
import gzip
import hashlib
import json
from pathlib import Path
import stat
import struct

def sha(b):
    return hashlib.sha256(b).hexdigest()

def padded(n):
    return (n + 2047) & ~2047

def pad(b):
    return b.ljust(padded(len(b)), b"\0")

def legacy_id(k, r):
    h = hashlib.sha1()
    for b in (k, r, b""):
        h.update(b)
        h.update(struct.pack("<I", len(b)))
    return h.digest()

def split_image(path, expected):
    b = path.read_bytes()
    assert sha(b) == expected, "Input image differs from successful run"
    assert b[:8] == b"ANDROID!"
    ks, ka, rs, ra, ss, sa, ta, page, dt, unused = struct.unpack_from("<10I", b, 8)
    assert (ka, ra, sa, ta, page, ss, dt, unused) == (0x8000,0x2000000,0xf00000,0x1e00000,2048,0,0,0)
    off = page + padded(ks)
    k, r = b[page:page+ks], b[off:off+rs]
    assert len(k) == ks and len(r) == rs and len(b) == off + padded(rs)
    assert b[576:596] == legacy_id(k, r)
    magic, start, end = struct.unpack_from("<III", k, 36)
    assert magic == 0x016f2818 and end > start
    d = k[end-start:]
    assert struct.unpack_from(">II", d) == (0xd00dfeed, len(d))
    return b[:page], k, r

h, k, _ = split_image(Path("input/e/kali-dory-stage03e-pmic-usb-NOT-FOR-FLASH.img"),
                     "0a3351572eb7976ea603676ad888e5d6689ae9c8aae57a1d668d2ccfff976853")
_, _, ram = split_image(Path("input/02/kali-dory-stage02-usb-adb-boot.img"),
                        "6cb4228505f5302018b0a709706569f9f9613b50613aea046366fa7074406d54")
assert ram == Path("input/02/stage02-initramfs.cpio.gz").read_bytes()
raw = gzip.decompress(ram)
pos = 0
new = bytearray()
seen = {}
found = 0
while True:
    header = raw[pos:pos+110]
    assert header[:6] == b"070701"
    f = [int(header[6+i*8:14+i*8],16) for i in range(13)]
    n, size = f[11], f[6]
    name = raw[pos+110:pos+110+n]
    assert name.endswith(b"\0")
    start = (pos+110+n+3)&~3
    data = raw[start:start+size]
    assert len(data) == size
    pos = (start+size+3)&~3
    path = name[:-1].decode().removeprefix("./")
    assert path not in seen, "Duplicate archive entry"
    seen[path] = (f[1], data)
    if path == "init":
        assert stat.S_ISREG(f[1]) and f[1] & 0o111
        data = Path("stage04/init").read_bytes()
        f[6] = len(data)
        found += 1
    new += b"070701" + b"".join(f"{v:08x}".encode() for v in f) + name
    new += b"\0" * (-len(new)%4)
    new += data
    new += b"\0" * (-len(new)%4)
    if path == "TRAILER!!!":
        break
assert found == 1 and not any(raw[pos:])
assert seen["usr/bin/adbd"][1][:4] == b"\x7fELF"
assert struct.unpack_from("<H", seen["usr/bin/adbd"][1],18)[0] == 40
key = base64.b64decode(seen["adb_keys"][1].split()[0], validate=True)
assert len(key) == 524 and struct.unpack_from("<I",key)[0] == 64
for name in ("bin/busybox","bin/sh","lib/ld-linux-armhf.so.3","etc/os-release"):
    assert name in seen, name
new += b"\0"*(-len(new)%512)
r = gzip.compress(new, compresslevel=9, mtime=0)
assert 0x8000+len(k)<0x1e00000 and 0x2000000+len(r)<0x2f00000
h = bytearray(h)
struct.pack_into("<I",h,16,len(r))
h[576:608] = legacy_id(k,r).ljust(32,b"\0")
image = bytes(h)+pad(k)+pad(r)
assert len(image) <= 22*1024*1024
out = Path("out")
out.mkdir(exist_ok=True)
path = out/"kali-dory-stage04-usb-adb-NOT-FOR-FLASH.img"
path.write_bytes(image)
_, checked_k, checked_r = split_image(path,sha(image))
assert checked_k == k and gzip.decompress(checked_r)==new
report = {
    "stage":"04",
    "kernel_source_run":47034027914,
    "ramdisk_source_run":46826394384,
    "kernel_dtb_sha256":sha(k),
    "adbd_sha256":sha(seen["usr/bin/adbd"][1]),
    "kernel_bytes":len(k),
    "ramdisk_bytes":len(r),
    "image_bytes":len(image),
    "sha256":sha(image),
    "hardware_verified":False,
    "host_auth_runtime_verified":False,
}
(out/"boot-report.json").write_text(json.dumps(report,indent=2)+"\n")
(out/"README.txt").write_text(
    "RAM boot only; do not flash. Reuses exact 03E kernel/DTB and 02 adbd, with owner public key. "
    "No network or storage mount. Authorization and USB shell not yet verified on hardware. "
    "Keep cradle connected. Reboots after 300 seconds unless an authorized shell creates /run/stage04.keep. "
    "Early failure times: 15 basic mounts, 25 devpts/configfs, 40 key, 65 PMIC provider, 90 UDC, "
    "110 gadget setup, 130 FunctionFS mount, 160 daemon/endpoints, 180 bind, 200 daemon exit after bind, "
    "240 never configured. Times approximate and measured from init.\n")
print(json.dumps(report,indent=2))
