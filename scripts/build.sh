#!/usr/bin/env bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true ]] || { echo 'Build only in GitHub Actions'; exit 2; }
cd "$(dirname "$0")/.."
mode="${1:-source}"
phase="${2:-all}"
[[ "$mode" == source || "$mode" == sdk || "$mode" == reconstruct ]] || exit 2
case "$phase" in all|prepare|toolchain|configure|kernel|packages|verify) ;; *) exit 2 ;; esac
run_phase() { [[ "$phase" == all || "$phase" == "$1" ]]; }
mkdir -p .work/logs .work/diagnostics
if run_phase prepare; then
  /usr/bin/python3 scripts/prepare.py "$mode" 2>&1 | tee .work/logs/prepare.log
fi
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
if run_phase toolchain && [[ "$mode" != sdk ]]; then
  make -j"$jobs" tools/download toolchain/download V=s 2>&1 | tee ../logs/download.log
  /usr/bin/python3 "$GITHUB_WORKSPACE/scripts/rebuild_toolchain.py" 2>&1 | tee ../logs/toolchain.log
fi
if run_phase configure; then
  if [[ "$mode" != sdk ]]; then
    make -j1 target/linux/dtb V=s 2>&1 | tee ../logs/kernel-configure.log
  fi
  cd "$GITHUB_WORKSPACE"
  /usr/bin/python3 scripts/check_kernel.py abi 2>&1 | tee .work/logs/kernel-abi.log
  /usr/bin/python3 scripts/check_toolchain.py 2>&1 | tee .work/logs/toolchain-check.log
  cd .work/openwrt
fi
if run_phase kernel; then
  if [[ "$mode" != sdk ]]; then
    make -j"$jobs" target/linux/compile V=s 2>&1 | tee ../logs/kernel-compile.log
  fi
  cd "$GITHUB_WORKSPACE"
  /usr/bin/python3 scripts/check_kernel.py 2>&1 | tee .work/logs/kernel-check.log
  cd .work/openwrt
fi
if run_phase packages; then
  # Buildroot resolves dependency targets from tmp/.packagedeps.
  # Do not compile every unrelated plugin selected by the original firmware.
  for pkg in oaf open-app-filter luci-app-oaf; do
    make -j"$jobs" "package/OpenAppFilter/$pkg/compile" V=s 2>&1 | tee "../logs/$pkg.log"
  done
fi
if run_phase verify; then
  cd "$GITHUB_WORKSPACE"
  /usr/bin/python3 scripts/verify_ipk.py 2>&1 | tee .work/logs/verification.log
fi
