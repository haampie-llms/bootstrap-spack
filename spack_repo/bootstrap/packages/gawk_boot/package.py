# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ReplacedMakefilePackage

from spack.package import *


class GawkBoot(ReplacedMakefilePackage):
    """GNU awk 3.0.4, for the early configure scripts and makefiles."""

    homepage = "https://www.gnu.org/software/gawk/"
    url = "https://mirrors.kernel.org/gnu/gawk/gawk-3.0.4.tar.gz"

    license("GPL-2.0-or-later")

    version("3.0.4", sha256="5cc35def1ff4375a8b9a98c2ff79e95e80987d24f0d42fdbb7b7039b3ddb3fb0")

    depends_on("tcc", type=("build", "link"))
    depends_on("grep-boot", type="build")

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        super().edit(spec, prefix)
        self.replace_bin_sh("builtin.c", "io.c")
