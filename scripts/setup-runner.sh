#!/usr/bin/env bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true ]] || { echo 'Build only in GitHub Actions'; exit 2; }
# Only remove preinstalled, unused SDKs on an ephemeral hosted runner.
[[ "${RUNNER_ENVIRONMENT:-}" == github-hosted ]] || { echo 'Expected GitHub-hosted runner'; exit 2; }
df -h .
sudo rm -rf -- /usr/share/dotnet /usr/local/lib/android /opt/ghc /usr/local/.ghcup /usr/share/swift /opt/hostedtoolcache/CodeQL
sudo docker image prune --all --force
sudo apt-get clean
df -h .
# Keep headroom for a full debug-enabled kernel and the original toolchain.
available_kb=$(df -Pk . | awk 'NR==2 {print $4}')
(( available_kb >= 40 * 1024 * 1024 )) || { echo 'Less than 40 GiB free; refusing another disk-exhaustion build'; exit 1; }
sudo apt-get update
sudo apt-get install -y build-essential clang flex bison g++ gawk gcc-multilib gettext git \
  libncurses-dev libssl-dev python3 python3-pyelftools python3-setuptools rsync unzip zlib1g-dev \
  file wget curl zstd xz-utils ccache bc libelf-dev dwarves kmod swig libpython3-dev \
  autoconf automake libtool pkgconf
mkdir -p .work/logs .work/diagnostics
{ uname -a; gcc --version; ld --version; python3 --version; pahole --version; df -h .; } > .work/diagnostics/runner.txt
