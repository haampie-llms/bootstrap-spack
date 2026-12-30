# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import TccPackage

from spack.package import *


class Bzip2Boot(TccPackage):
    """bzip2, built by tcc."""

    homepage = "https://sourceware.org/bzip2/"
    url = "https://sourceware.org/pub/bzip2/bzip2-1.0.8.tar.gz"

    license("bzip2-1.0.6")

    version(
        "1.0.8",
        sha256="ab5a03176ee106d3f0fa90e381da478ddae405918153cca248e682cd0c4a2269",
        expand=False,
    )

    depends_on("gmake-boot", type="build")
    depends_on("gzip-boot", type="build")
    depends_on("patch-boot", type="build")

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        # The ungz of stage0-posix fails on this archive
        Executable(spec["gzip-boot"].prefix.bin.gzip)("-d", "bzip2-1.0.8.tar.gz")
        self.tool("untar")("--non-strict", "--file", "bzip2-1.0.8.tar")
        with working_dir("bzip2-1.0.8"):
            self.apply_patch("coreutils.patch")

    def build(self, spec: Spec, prefix: Prefix) -> None:
        with working_dir("bzip2-1.0.8"):
            cflags = "-Wall -Winline -O2 -D_FILE_OFFSET_BITS=64"
            self.make("CC=tcc", "AR=tcc -ar", "LDFLAGS=-static", f"CFLAGS={cflags}", "bzip2")

    def install(self, spec: Spec, prefix: Prefix) -> None:
        mkdirp(prefix.bin)
        install("bzip2-1.0.8/bzip2", prefix.bin.bzip2)
        install("bzip2-1.0.8/bzip2", prefix.bin.bunzip2)
