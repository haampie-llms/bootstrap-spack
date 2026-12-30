#!/bin/sh
# SPDX-License-Identifier: (Apache-2.0 OR MIT)
#
# Usage: tests/checksums.sh files STORE     lists all installed files: mode, path, sha256
#        tests/checksums.sh packages FILES  one checksum per package, from that list
#
# Results are only the same for the same path of STORE, because files contain it.
set -eu
export LC_ALL=C
case $1 in
  files)
    cd "$2"
    find linux-* -mindepth 1 -name .spack -prune -o -type f -printf '%m %p ' \
      -exec sha256sum {} \; -o -type l -printf 'link %p %l\n' -o -type d -printf '%m %p\n' | sort
    ;;
  packages)
    tmp=$(mktemp -d)
    trap 'rm -rf "$tmp"' EXIT
    sort "$2" | awk -v dir="$tmp" '{ split($2, p, "/"); print > (dir "/" p[2]) }'
    cd "$tmp"
    sha256sum -- *
    ;;
  *) exit 1 ;;
esac
