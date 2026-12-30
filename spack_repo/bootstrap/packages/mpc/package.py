# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ConfigurePackage

from spack.package import *


class Mpc(ConfigurePackage):
    """Multiple precision complex arithmetic library."""

    homepage = "https://www.multiprecision.org/mpc/"
    url = "https://ftpmirror.gnu.org/mpc/mpc-1.0.3.tar.gz"

    license("LGPL-3.0-or-later")

    version("1.0.3", sha256="617decc6ea09889fb08ede330917a00b16809b8db88c29c31bfbb49cbf88ecc3")

    depends_on("tcc", type=("build", "link"))
    depends_on("gmp")
    depends_on("mpfr")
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
            f"--with-mpfr={self.spec['mpfr'].prefix}",
            "--enable-static",
            "--disable-shared",
        ]
