#!/bin/sh
# SPDX-License-Identifier: (Apache-2.0 OR MIT)
#
# Usage: [PACKAGE=NAME] tests/start.sh TARGET
#
# Install without Spack from ./mirror to ./store, as described in README.md.
set -eu
case $1 in
  x86_64) seed=AMD64 script=kaem.amd64 ;;
  aarch64) seed=AArch64 script=kaem.aarch64 ;;
esac
repo=$(cd "$(dirname "$0")/.." && pwd)
top=$PWD
rm -rf stage0-posix-1.9.1
# Nothing can verify this one later
sha256=f4fdda675de90ab034fd3467ef43cddff61b3d372f8e0e5c2d25d145f224226f
seed_archive=mirror/_source-cache/archive/f4/$sha256.tar.gz
echo "$sha256  $seed_archive" | sha256sum -c -
tar -xzf "$seed_archive"
cp "$repo/specs/start-$1.kaem" stage0-posix-1.9.1/after.kaem
cd stage0-posix-1.9.1
env -i REPO="$repo" MIRROR="$top/mirror" STORE="$top/store" STAGE="$top/stage" \
  PACKAGE="${PACKAGE:-gcc}" JOBS="$(nproc)" \
  "./bootstrap-seeds/POSIX/$seed/kaem-optional-seed" "$script"
# The seed exits with 0 after an error too
ls -d "$top/store/linux-$1/${PACKAGE:-gcc}"-[0-9]*/.spack/spec.json
