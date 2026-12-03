#!/usr/bin/env bash
set -euo pipefail
SYSROOT="$(realpath "$1")"
SRC="$(realpath "$2")"
export SYSROOT
export TARGET=arm-linux-gnueabihf
export DEB_HOST_ARCH=armhf DEB_HOST_MULTIARCH="$TARGET"
export CCACHE_DIR="${CCACHE_DIR:-$HOME/.cache/dory-ccache}"
export CCACHE_BASEDIR="$(dirname "$SYSROOT")"
mkdir -p "$CCACHE_DIR"
ccache --max-size=1G
ccache --zero-stats

# Only native host compilers are allowed on the compilation path.
export HOST_CLANG="$(command -v clang)"
export HOST_CLANGXX="$(command -v clang++)"
export HOST_CCache="$(command -v ccache)"
readelf -h "$(realpath "$HOST_CLANG")" | grep -E 'Machine:.*X86-64'
GCCDIR="$(find "$SYSROOT/usr/lib/gcc/$TARGET" -mindepth 1 -maxdepth 1 -type d | sort -V | tail -1)"
test -n "$GCCDIR" && test -f "$GCCDIR/libgcc.a"
test -d "$SYSROOT/usr/include/c++"
export GCCDIR
WRAP="$(mktemp -d)"
trap 'rm -rf "$WRAP"' EXIT
cat > "$WRAP/clang++" <<'WRAPPER'
#!/usr/bin/env bash
set -euo pipefail
args=()
for a in "$@"; do
  case "$a" in
    -I/usr/*) args+=("-I$SYSROOT${a:2}");;
    -L/usr/*) args+=("-L$SYSROOT${a:2}");;
    *) args+=("$a");;
  esac
done
compiler="$HOST_CLANGXX"
if [[ ${0##*/} == clang ]]; then compiler="$HOST_CLANG"; fi
exec "$HOST_CCache" "$compiler" --target="$TARGET" --sysroot="$SYSROOT" \
  --gcc-toolchain="$SYSROOT/usr" -B"$GCCDIR" \
  -march=armv7-a -mfpu=vfpv3-d16 -mfloat-abi=hard \
  "${args[@]}"
WRAPPER
chmod +x "$WRAP/clang++"
ln -s clang++ "$WRAP/clang"
export PATH="$WRAP:$PATH"
cd "$SRC"
export PLATFORM_TOOLS_VERSION=34.0.5
export DEB_VERSION="$(dpkg-parsechangelog -SVersion)"
# Source guards also execute a syntax-only compiler test, now through the cross wrapper.
python3 "$OLDPWD/stage04b/patch-adbd.py"
mkdir -p debian/out/system
export CXX=clang++ CC=clang
export CXXFLAGS="-O2 -g0 -fPIC -std=gnu++20 -fstack-protector-strong -include stdint.h -include limits.h"
export CPPFLAGS="-D_FILE_OFFSET_BITS=64 -D_TIME_BITS=64 -D_FORTIFY_SOURCE=2 -DNDEBUG -fno-exceptions -fno-strict-aliasing"
export LDFLAGS="-fuse-ld=lld -Wl,-z,relro,-z,now -Wl,-rpath-link,$SYSROOT/usr/lib/$TARGET/android -Wl,-rpath-link,$SYSROOT/usr/lib/$TARGET -L$SYSROOT/usr/lib/$TARGET/android"
# Probe the ABI and the library search path before compiling the daemon.
printf '#include <iostream>\nint main(){std::cout << "armhf cross probe";}\n' > "$WRAP/probe.cpp"
clang++ "$WRAP/probe.cpp" -fuse-ld=lld -o "$WRAP/probe"
readelf -h "$WRAP/probe" | grep -E 'Machine:.*ARM'
readelf -A "$WRAP/probe" | grep 'Tag_ABI_VFP_args: VFP registers'
readelf -l "$WRAP/probe" | grep 'ld-linux-armhf.so.3'
jobs="$(nproc)"
echo "Native cross compiler: $HOST_CLANGXX, parallel jobs: $jobs"
# Use distro-provided shared libraries rather than rebuilding libbase/liblog/libcutils.
for lib in base log cutils; do
  test -e "$SYSROOT/usr/lib/$TARGET/android/lib$lib.so"
done
for target in libadb libcrypto_utils adbd; do
  make -j"$jobs" -f "debian/system/$target.mk"
done
test -x debian/out/system/adbd
readelf -h debian/out/system/adbd | grep -E 'Machine:.*ARM'
readelf -A debian/out/system/adbd | grep 'Tag_ABI_VFP_args: VFP registers'
readelf -l debian/out/system/adbd | grep 'ld-linux-armhf.so.3'
readelf -d debian/out/system/adbd
llvm-strip --strip-unneeded debian/out/system/adbd
ccache --show-stats
