# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ConfigurePackage

from spack.package import *


class Sed(ConfigurePackage):
    """GNU sed, which unlike the seed supports sed -E."""

    homepage = "https://www.gnu.org/software/sed/"
    url = "https://ftpmirror.gnu.org/sed/sed-4.9.tar.xz"

    license("GPL-3.0-or-later")

    version("4.9", sha256="6e226b732e1cd739464ad6862bd1a1aba42d7982922da7a53519631d24975181")

    depends_on("gcc-boot0", type="build")
    depends_on("binutils-boot0", type="build")
    depends_on("xz", type="build")
    depends_on("gmake", type="build")
    depends_on("grep-boot", type="build")
    depends_on("gawk-boot", type="build")
    depends_on("diffutils", type="build")
    depends_on("findutils", type="build")

    def configure_args(self):
        # GCC 4.7 cannot remap the build directory in debug info
        return [
            "CC=gcc",
            "CFLAGS=-O2",
            f"--build={self.triple('musl')}",
            f"--host={self.triple('musl')}",
            "--disable-nls",
        ]
