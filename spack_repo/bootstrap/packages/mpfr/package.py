# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ConfigurePackage

from spack.package import *


class Mpfr(ConfigurePackage):
    """Multiple precision floating point library."""

    homepage = "https://www.mpfr.org/"
    url = "https://ftpmirror.gnu.org/mpfr/mpfr-2.4.2.tar.gz"

    license("LGPL-2.1-or-later")

    version("2.4.2", sha256="246d7e184048b1fc48d3696dd302c9774e24e921204221540745e5464022b637")

    depends_on("tcc", type=("build", "link"))
    depends_on("gmp")
    depends_on("binutils-boot0", type="build")
    depends_on("gmake", type="build")
    depends_on("grep-boot", type="build")
    depends_on("gawk-boot", type="build")
    depends_on("diffutils", type="build")

    def configure_args(self):
        triple = self.triple()
        return [
            "CC=tcc",
            "CFLAGS=-DHAVE_ALLOCA_H",
            f"--build={triple}",
            f"--host={triple}",
            f"--with-gmp={self.spec['gmp'].prefix}",
            "--enable-static",
            "--disable-shared",
        ]
