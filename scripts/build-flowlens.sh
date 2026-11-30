#!/usr/bin/env bash
set -euo pipefail
mkdir -p .work/flowlens/{logs,downloads,artifacts}
exec > >(tee .work/flowlens/logs/build.log) 2>&1
readarray -t lock < <(python3 -c 'import json; d=json.load(open("config/flowlens-lock.json")); print(d["sdk_url"]); print(d["sdk_sha256"]); print(d["source"]); print(d["commit"])')
archive=.work/flowlens/downloads/sdk.tar.zst
if ! echo "${lock[1]}  $archive" | sha256sum -c -; then
 curl --fail --location --retry 3 "${lock[0]}" -o "$archive"
fi
echo "${lock[1]}  $archive" | sha256sum -c -
mkdir -p .work/flowlens/sdk
tar -xf "$archive" -C .work/flowlens/sdk --strip-components=1
git clone "${lock[2]}" .work/flowlens/source
git -C .work/flowlens/source checkout --detach "${lock[3]}"
(cd .work/flowlens/source; sh -n root/usr/libexec/rpcd/luci.flowlens; sh tests/test_rpc_devices.sh; node --check htdocs/luci-static/resources/view/flowlens/overview.js)
(cd .work/flowlens/source/web; npm ci; npm test; npm run build)
git -C .work/flowlens/source diff --exit-code -- htdocs/
python3 - <<'PATCH'
from pathlib import Path
root=Path('.work/flowlens/source')
css=Path('config/flowlens-theme.css').read_text()
p=root/'web/src/styles.css';p.write_text(p.read_text()+'\n'+css)
for rel in ['web/src/main.jsx','htdocs/luci-static/resources/view/flowlens/overview.js']:
 p=root/rel;p.write_text(p.read_text().replace('0.1.27','0.1.27-s20p1'))
p=root/'Makefile';p.write_text(p.read_text().replace('PKG_RELEASE:=1','PKG_RELEASE:=2'))
for rel in ['README.md','README.zh-CN.md']:
 p=root/rel;p.write_text(p.read_text()+'\nS20P: scoped responsive visibility guards for LuCI theme compatibility.\n')
PATCH
(cd .work/flowlens/source/web; npm run build)
# The local theme patch is rebuilt from source after the upstream reproducibility check.
cp -a .work/flowlens/source .work/flowlens/sdk/package/luci-app-flowlens
cd .work/flowlens/sdk
./scripts/feeds update -a
./scripts/feeds install luci-base nlbwmon ip-full
printf 'CONFIG_PACKAGE_luci-app-flowlens=m\n' >> .config
make defconfig
make package/luci-app-flowlens/compile -j2 V=s
find bin/packages -name 'luci-app-flowlens_*.ipk' -exec cp {} ../artifacts/ \;
cd ../artifacts
test "$(find . -name '*.ipk' | wc -l)" -eq 1
sha256sum *.ipk > SHA256SUMS
printf '%s\n' 'Pure LuCI package. SDK kernel ABI does not match router; no kernel packages are delivered. Device compatibility verification is required before installation.' > COMPATIBILITY.txt
