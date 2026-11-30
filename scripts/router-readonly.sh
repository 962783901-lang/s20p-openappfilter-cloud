#!/bin/sh
# Run manually on the router. Only reads; no files/config/services are changed.
set -eu
printf 'KERNEL\t%s\n' "$(uname -r)"
printf 'BOARD\t%s\n' "$(cat /tmp/sysinfo/board_name)"
opkg list-installed | awk -F ' - ' '{ printf "PKG\t%s\t%s\n", $1, $2 }'
# Only package names/versions and hashes are collected. No UCI, password, network or key data.
for f in /lib/*.so* /usr/lib/*.so*; do
  [ -f "$f" ] || continue
  hash="$(sha256sum "$f")"
  printf 'LIB\t%s\t%s\n' "${f##*/}" "${hash%% *}"
done
found=0
for f in /lib/modules/"$(uname -r)"/*.ko; do
  [ -f "$f" ] || continue
  hash="$(sha256sum "$f")"
  printf 'MOD\t%s\t%s\n' "${f##*/}" "${hash%% *}"
  if [ "$found" = 0 ] && command -v modinfo >/dev/null 2>&1; then
    # OpenWrt ubox modinfo accepts a module argument, without kmod's -F option.
    if info="$(modinfo "$f" 2>/dev/null)"; then
      vermagic="$(printf '%s\n' "$info" | sed -n 's/^[[:space:]]*vermagic:[[:space:]]*//p')"
      if [ -n "$vermagic" ]; then
        printf 'VERMAGIC\t%s\n' "$vermagic"
        found=1
      fi
    fi
  fi
done
if [ "$found" = 0 ]; then
  printf 'NOTE\tNo existing module vermagic could be read; supply it separately using an existing read-only tool.\n'
fi
