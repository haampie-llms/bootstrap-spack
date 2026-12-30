# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ConfigurePackage

from spack.package import *


class Gmp(ConfigurePackage):
    """GNU multiple precision arithmetic library."""

    homepage = "https://gmplib.org/"
    url = "https://ftpmirror.gnu.org/gmp/gmp-4.3.2.tar.gz"

    license("LGPL-3.0-or-later")

    version("4.3.2", sha256="7be3ad1641b99b17f6a8be6a976f1f954e997c41e919ad7e0c418fe848c13c97")

    depends_on("tcc", type=("build", "link"))
    depends_on("binutils-boot0", type="build")
    depends_on("gmake", type="build")
    depends_on("grep-boot", type="build")
    depends_on("gawk-boot", type="build")
    depends_on("diffutils", type="build")
    depends_on("m4", type="build")

    def configure_args(self):
        # An unknown cpu disables assembly, which tcc cannot build
        triple = "none-unknown-linux-gnu"
        return [
            "CC=tcc",
            "CFLAGS=-DHAVE_ALLOCA_H",
            f"--build={triple}",
            f"--host={triple}",
            "--enable-static",
            "--disable-shared",
        ]
