#!/usr/bin/env bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true ]] || { echo 'Build only in GitHub Actions'; exit 2; }
sudo apt-get update
sudo apt-get install -y build-essential clang flex bison g++ gawk gcc-multilib gettext git \
  libncurses-dev libssl-dev python3 python3-pyelftools python3-setuptools rsync unzip zlib1g-dev \
  file wget curl zstd xz-utils ccache bc libelf-dev dwarves kmod swig libpython3-dev \
  autoconf automake libtool pkgconf
mkdir -p .work/logs .work/diagnostics
{ uname -a; gcc --version; ld --version; python3 --version; pahole --version; df -h .; } > .work/diagnostics/runner.txt
