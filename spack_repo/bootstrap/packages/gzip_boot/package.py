# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import TccPackage

from spack.package import *


class GzipBoot(TccPackage):
    """GNU gzip, built by tcc."""

    homepage = "https://www.gnu.org/software/gzip/"
    url = "https://mirrors.kernel.org/gnu/gzip/gzip-1.2.4.tar.gz"

    license("GPL-2.0-or-later")

    version(
        "1.2.4",
        sha256="1ca41818a23c9c59ef1d5e1d00c0d5eaa2285d931c0fb059637d7c0cc02ad967",
        expand=False,
    )

    depends_on("gmake-boot", type="build")
    depends_on("patch-boot", type="build")

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        self.unpack("gzip-1.2.4.tar.gz")
        with working_dir("gzip-1.2.4"):
            install(join_path(self.package_dir, "files", "Makefile"), "Makefile")
            override = join_path(self.package_dir, "files", "stat_override.c")
            self.concatenate("gzip.c", override, "gzip.c")
            self.apply_patch("removecrc.patch")
            self.apply_patch("makecrc-write-to-file.patch")

    def build(self, spec: Spec, prefix: Prefix) -> None:
        with working_dir("gzip-1.2.4"):
            # Generate a table
            Executable(spec["tcc"].prefix.bin.tcc)("-static", "-o", "makecrc", "sample/makecrc.c")
            Executable("./makecrc")()
            self.concatenate("util.c", "util.c", "crc.c")
            self.make("-f", "Makefile")

    def install(self, spec: Spec, prefix: Prefix) -> None:
        mkdirp(prefix.bin)
        install("gzip-1.2.4/gzip", prefix.bin.gzip)
        install("gzip-1.2.4/gzip", prefix.bin.gunzip)
