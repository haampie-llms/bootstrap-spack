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
tar -xzf mirror/_source-cache/archive/f4/f4fdda*.tar.gz
cp "$repo/specs/start-$1.kaem" stage0-posix-1.9.1/after.kaem
cd stage0-posix-1.9.1
env -i REPO="$repo" MIRROR="$top/mirror" STORE="$top/store" STAGE="$top/stage" \
  PACKAGE="${PACKAGE:-gcc}" JOBS="$(nproc)" \
  "./bootstrap-seeds/POSIX/$seed/kaem-optional-seed" "$script"
# The seed exits with 0 after an error too
ls -d "$top/store/linux-$1/${PACKAGE:-gcc}"-[0-9]*/.spack/spec.json
