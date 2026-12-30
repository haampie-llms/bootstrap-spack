# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ConfigurePackage

from spack.package import *


class Dash(ConfigurePackage):
    """The shell of the final packages, statically linked."""

    homepage = "http://gondor.apana.org.au/~herbert/dash/"
    url = "http://gondor.apana.org.au/~herbert/dash/files/dash-0.5.13.4.tar.gz"

    license("BSD-3-Clause")

    version("0.5.13.4", sha256="d10dfd41cda59165560db39ca915c2c4a7636fff04281d8d2df77ad92c753e2b")

    depends_on("gcc-boot2", type="build")
    depends_on("binutils-boot1", type="build")
    depends_on("glibc-boot", type="build")
    depends_on("gawk", type="build")
    depends_on("gmake", type="build")
    depends_on("grep-boot", type="build")
    depends_on("diffutils", type="build")
    depends_on("findutils", type="build")
    depends_on("sed", type="build")
    depends_on("tar", type="build")
    depends_on("xz", type="build")

    def configure_args(self):
        triple = self.triple()
        compiler = self.spec["gcc-boot2"].prefix.bin.gcc
        glibc = self.spec["glibc-boot"].prefix
        return [
            f"CC={compiler} -B{glibc.lib} -I{glibc.include} -static",
            f"CFLAGS=-O2 {self.file_prefix_map}",
            f"--build={triple}",
            f"--host={triple}",
            "--enable-static",
        ]

    @run_after("install")
    def link_sh(self) -> None:
        symlink("dash", self.prefix.bin.sh)
