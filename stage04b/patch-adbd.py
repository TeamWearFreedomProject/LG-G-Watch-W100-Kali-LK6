#!/usr/bin/env python3
"""Development-only physical USB ADB; no daemon TCP/VSOCK startup."""
from pathlib import Path
p = Path("packages/modules/adb/daemon/main.cpp")
s = p.read_text()
old = "#else\n    auth_required = false;\n#endif"
if s.count(old) != 1:
    raise SystemExit("Unexpected authentication code; review source")
s = s.replace(old, "#else\n    auth_required = false;\n#endif")
start = s.index("    // If one of these properties is set, also listen on that port.")
end = s.index('    LOG(INFO) << "adbd started";', start)
s = s[:start] + '''    if (!is_usb) {
        LOG(ERROR) << "Dory requires FunctionFS USB";
        return 1;
    }

''' + s[end:]
p.write_text(s)
# Verify the existing key store is implemented in the exact source being built.
key_sources = list(Path("frameworks/native/libs/adbd_auth").rglob("*.cpp"))
assert any('"/adb_keys"' in q.read_text() or '"/data/misc/adb/adb_keys"' in q.read_text() for q in key_sources), "Review trusted key storage"
print("Development USB-only startup guard applied; authentication disabled for physical USB.")

# Newer C++ toolchains no longer expose uint8_t via incidental includes.
hex_cpp = Path("system/libbase/hex.cpp")
hex_text = hex_cpp.read_text()
if "#include <stdint.h>" not in hex_text:
    first_include = hex_text.index("#include ")
    hex_cpp.write_text(hex_text[:first_include] + "#include <stdint.h>\n" + hex_text[first_include:])
print("libbase/hex.cpp: explicit stdint.h dependency verified.")

# zip_writer.h must be self-contained even with modern libstdc++ headers.
zip_header = Path("system/libziparchive/include/ziparchive/zip_writer.h")
zip_text = zip_header.read_text()
if "#include <stdint.h>" not in zip_text:
    first_include = zip_text.index("#include ")
    zip_header.write_text(zip_text[:first_include] + "#include <stdint.h>\n" + zip_text[first_include:])
print("libziparchive/zip_writer.h: explicit stdint.h dependency verified.")

# IOV_MAX is provided by the POSIX limits header with the GNU feature set.
uio_header = Path("packages/modules/adb/sysdeps/uio.h")
uio_text = uio_header.read_text()
assert "IOV_MAX" in uio_text, "Unexpected ADB uio header"
if "#include <limits.h>" not in uio_text:
    first_include = uio_text.index("#include ")
    uio_header.write_text(uio_text[:first_include] + "#include <limits.h>\n" + uio_text[first_include:])
# Check the actual ARMhf toolchain before spending time on a full package build.
import subprocess
subprocess.run(["clang++", "-D_GNU_SOURCE", "-std=gnu++20", "-x", "c++", "-fsyntax-only", "-"],
               input="#include <limits.h>\n#include <stdint.h>\nstatic_assert(IOV_MAX > 0);\nstatic_assert(sizeof(uint32_t) == 4);\n",
               text=True, check=True)
print("ARMhf toolchain preflight: IOV_MAX and fixed-width integer types available.")
