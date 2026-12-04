#!/usr/bin/env bash
# Fetch the exact published common driver series; preserve original mail and author.
set -euo pipefail
mkdir -p out/patch-audit
audit="$PWD/out/patch-audit"
git -C linux-6.18 init -q
for n in $(seq 2 10); do
    id="20260809-msm8974-iommu-upstream-v1-$n-87f5cd492560@oss.qualcomm.com"
    file="$audit/$(printf '%02d' "$n")"
    # Public archive mirrors serve the same mailing-list messages.
    # Retain the existing message-ID, author, path and git apply validation.
    fetched=0
    for archive in \
        https://lore-kernel.gnuweeb.org/linux-arm-msm \
        https://lore.landau.one/lkml \
        https://lore.kernel.org/linux-arm-msm; do
        if curl --fail --location --retry 1 --connect-timeout 15 --max-time 90 \
            "$archive/$id/raw" -o "$file.eml.tmp"; then
            if python3 - "$file.eml.tmp" "$id" <<'VERIFY'
import email,sys
from pathlib import Path
b=Path(sys.argv[1]).read_bytes()
if b.startswith(b"From "): b=b.split(b"\n",1)[1]
m=email.message_from_bytes(b)
assert m.get("Message-ID","").strip()=="<"+sys.argv[2]+">"
assert "dmitry.baryshkov@oss.qualcomm.com" in m.get("From","")
assert b"diff --git " in b or m.is_multipart()
VERIFY
            then
                mv "$file.eml.tmp" "$file.eml"
                printf '%s\n' "$archive/$id/raw" > "$file.source"
                fetched=1
                break
            fi
        fi
        rm -f "$file.eml.tmp"
    done
    test "$fetched" = 1 || { echo "No validated archive copy for $id" >&2; exit 1; }
    python3 - "$file.eml" "$id" <<'PY'
import email,sys
from pathlib import Path
b=Path(sys.argv[1]).read_bytes()
if b.startswith(b"From "): b=b.split(b"\n",1)[1]
m=email.message_from_bytes(b)
assert m.get("Message-ID","").strip()=="<"+sys.argv[2]+">", "Incorrect patch message"
assert "dmitry.baryshkov@oss.qualcomm.com" in m.get("From",""), "Unexpected author"
PY
    git mailinfo "$file.message" "$file.patch" < "$file.eml" > "$file.author"
    test -s "$file.patch"
    python3 - "$file.patch" <<'PY'
import re,sys
from pathlib import Path
s=Path(sys.argv[1]).read_text()
paths=re.findall(r"^diff --git a/(\S+) b/(\S+)$",s,re.M)
allowed={"drivers/iommu/arm/Kconfig",
         "drivers/iommu/arm/arm-smmu/arm-smmu.h",
         "drivers/iommu/arm/arm-smmu/qcom_iommu.c"}
assert paths and all(a==b and a in allowed for a,b in paths), paths
PY
    candidate="$file.patch"
    if [ "$n" = 5 ]; then
        # 6.18 predates the runtime-PM wrapper around the probe-time FSR clear.
        # Preserve the upstream guard, adapting only this known hunk.
        python3 - "$file.patch" "$file.adapted.patch" <<'BACKPORT'
import hashlib,sys
from pathlib import Path
p=Path(sys.argv[1])
assert hashlib.sha256(p.read_bytes()).hexdigest()=="6c799c6011fbab03ae990e87527617106401978f0fa62a2f1c84a256d794f2a0"
s=p.read_text()
old='''-\tif (!ctx->secured_ctx) {
+\tif (!ctx->secured_ctx && !qcom_iommu->cfg) {
 \t\tret = pm_runtime_resume_and_get(dev->parent);
 \t\tif (ret)
 \t\t\treturn ret;
'''
new='''-\tif (!ctx->secured_ctx)
+\tif (!ctx->secured_ctx && !qcom_iommu->cfg)
 \t\tiommu_writel(ctx, ARM_SMMU_CB_FSR, iommu_readl(ctx, ARM_SMMU_CB_FSR));
'''
assert s.count(old)==1
assert s.count('@@ -749,9 +773,10')==1
s=s.replace(old,new).replace('@@ -749,9 +773,10','@@ -749,7 +773,8')
assert hashlib.sha256(s.encode()).hexdigest()=="75334637b35f6df4f31a6314884cd5b6bb8807ef9211e5caf409287ed16cb67f"
Path(sys.argv[2]).write_text(s)
BACKPORT
        candidate="$file.adapted.patch"
    fi
    git -C linux-6.18 apply --check --verbose "$candidate" 2>&1 | tee "$file.check.log"
    git -C linux-6.18 apply --verbose "$candidate" 2>&1 | tee "$file.apply.log"
done
(cd "$audit" && sha256sum *.eml *.patch > SHA256SUMS)
echo "Common patches 02-10 applied to Linux 6.18" | tee "$audit/result.txt"
