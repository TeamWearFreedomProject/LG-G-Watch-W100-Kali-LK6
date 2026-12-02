#!/usr/bin/env python3
"""Reuse the verified Stage 01 kernel/DTB; change only the ramdisk."""
import hashlib
import json
from pathlib import Path
import struct

out = Path("out")
src = Path("input/boot/kali-dory-stage01-diagnostic-boot.img")
old = src.read_bytes()
report = json.loads((src.parent / "boot-report.json").read_text())
assert hashlib.sha256(old).hexdigest() == report["sha256"]
assert old[:8] == b"ANDROID!"
ks, ka, rs, ra, ss, sa, ta, page, dt, unused = struct.unpack_from("<10I", old, 8)
assert (ka, ra, sa, ta, page, ss, dt, unused) == (0x8000, 0x2000000, 0xf00000, 0x1e00000, 2048, 0, 0, 0)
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
kernel = old[page:page+ks]
off = page + padded(ks)
old_ramdisk = old[off:off+rs]
assert len(kernel) == ks and len(old_ramdisk) == rs
assert old[576:596] == legacy_id(kernel, old_ramdisk)
ramdisk = (out / "stage02-initramfs.cpio.gz").read_bytes()
assert ka + ks < ta and ra + len(ramdisk) < 0x2f00000
header = bytearray(old[:page])
struct.pack_into("<I", header, 16, len(ramdisk))
header[576:608] = legacy_id(kernel, ramdisk).ljust(32, b"\0")
image = bytes(header) + pad(kernel) + pad(ramdisk)
assert len(image) <= 22 * 1024 * 1024, "Conservative total image limit exceeded"
assert image[page:page+ks] == kernel
assert image[off:off+len(ramdisk)] == ramdisk
assert image[576:596] == legacy_id(kernel, ramdisk)
path = out / "kali-dory-stage02-usb-adb-boot.img"
path.write_bytes(image)
report.update({
    "stage": "02",
    "stage01_sha256": hashlib.sha256(old).hexdigest(),
    "kernel_dtb_sha256": hashlib.sha256(kernel).hexdigest(),
    "ramdisk_bytes": len(ramdisk),
    "image_bytes": len(image),
    "sha256": hashlib.sha256(image).hexdigest(),
    "adb_enabled": True,
    "auth_required_source_patch": True,
    "usb_only_startup_source_patch": True,
    "host_auth_runtime_verified": False,
    "hardware_verified": False,
})
(out / "boot-report.json").write_text(json.dumps(report, indent=2) + "\n")
(out / "README.txt").write_text("Experimental RAM-only candidate. Do not flash. USB enumeration and authorization are not yet tested on hardware. The artifact contains the owner's ADB public key, never the private key.\n")
print(json.dumps(report, indent=2))
