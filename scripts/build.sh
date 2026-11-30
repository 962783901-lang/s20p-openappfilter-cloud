#!/usr/bin/env bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true ]] || { echo 'Build only in GitHub Actions'; exit 2; }
cd "$(dirname "$0")/.."
mode="${1:-source}"
[[ "$mode" == source || "$mode" == sdk || "$mode" == reconstruct ]] || exit 2
mkdir -p .work/logs .work/diagnostics
# A fresh runner is required; only downloads and ccache are restored, never compiled kernel state.
/usr/bin/python3 scripts/prepare.py "$mode" 2>&1 | tee .work/logs/prepare.log
cd .work/openwrt
export CCACHE_DIR="$GITHUB_WORKSPACE/.work/ccache"
export CCACHE_BASEDIR="$PWD"
mkdir -p "$GITHUB_WORKSPACE/.work/downloads"
if [[ -d dl && ! -L dl ]]; then
  rsync -a dl/ "$GITHUB_WORKSPACE/.work/downloads/"
  mv dl dl.sdk-original
fi
[[ -L dl ]] || ln -s "$GITHUB_WORKSPACE/.work/downloads" dl
jobs="${BUILD_JOBS:-2}"
make -j"$jobs" tools/download toolchain/download V=s 2>&1 | tee ../logs/download.log
if [[ "$mode" != sdk ]]; then
  /usr/bin/python3 "$GITHUB_WORKSPACE/scripts/rebuild_toolchain.py" 2>&1 | tee ../logs/toolchain.log
  # Configures the kernel using the original rules; DTBs are not firmware images.
  make -j1 target/linux/dtb V=s 2>&1 | tee ../logs/kernel-configure.log
fi
cd "$GITHUB_WORKSPACE"
/usr/bin/python3 scripts/check_kernel.py abi 2>&1 | tee .work/logs/kernel-abi.log
/usr/bin/python3 scripts/check_toolchain.py 2>&1 | tee .work/logs/toolchain-check.log
cd .work/openwrt
if [[ "$mode" != sdk ]]; then
  # No world/image/sysupgrade target is invoked. Build vmlinux and all original selected kernel symbols.
  make -j"$jobs" target/linux/compile V=s 2>&1 | tee ../logs/kernel-compile.log
fi
cd "$GITHUB_WORKSPACE"
/usr/bin/python3 scripts/check_kernel.py 2>&1 | tee .work/logs/kernel-check.log
cd .work/openwrt
# Compile original selected package dependencies as well as OAF; no firmware image is generated.
make -j"$jobs" package/compile V=s 2>&1 | tee ../logs/packages.log
for pkg in oaf open-app-filter luci-app-oaf; do
  make -j1 "package/OpenAppFilter/$pkg/compile" V=s 2>&1 | tee "../logs/$pkg.log"
done
cd "$GITHUB_WORKSPACE"
/usr/bin/python3 scripts/verify_ipk.py 2>&1 | tee .work/logs/verification.log
