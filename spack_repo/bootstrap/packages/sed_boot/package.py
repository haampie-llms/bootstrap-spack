# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import TccPackage

from spack.package import *


class SedBoot(TccPackage):
    """GNU sed, built by tcc."""

    homepage = "https://www.gnu.org/software/sed/"
    url = "https://mirrors.kernel.org/gnu/sed/sed-4.0.9.tar.gz"

    license("GPL-2.0-or-later")

    version(
        "4.0.9",
        sha256="c365874794187f8444e5d22998cd5888ffa47f36def4b77517a808dec27c0600",
        expand=False,
    )

    depends_on("gmake-boot", type="build")

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        self.unpack("sed-4.0.9.tar.gz")
        with working_dir("sed-4.0.9"):
            install(join_path(self.package_dir, "files", "Makefile"), "Makefile")
            self.concatenate("config.h")
            install("lib/regex_.h", "lib/regex.h")

    def build(self, spec: Spec, prefix: Prefix) -> None:
        with working_dir("sed-4.0.9"):
            self.make("-f", "Makefile")

    def install(self, spec: Spec, prefix: Prefix) -> None:
        mkdirp(prefix.bin)
        install("sed-4.0.9/sed/sed", prefix.bin.sed)
