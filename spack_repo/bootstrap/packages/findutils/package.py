# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ConfigurePackage

from spack.package import *


class Findutils(ConfigurePackage):
    """GNU findutils. The libtool in libstdc++ needs find to merge archives."""

    homepage = "https://www.gnu.org/software/findutils/"
    url = "https://mirrors.kernel.org/gnu/findutils/findutils-4.2.33.tar.gz"

    license("GPL-3.0-or-later")

    version("4.2.33", sha256="813cd9405aceec5cfecbe96400d01e90ddad7b512d3034487176ce5258ab0f78")

    depends_on("tcc", type=("build", "link"))
    depends_on("grep-boot", type="build")

    # The archiver of tcc does not have the u mode, which is in the default ARFLAGS
    build_targets = ("MAKEINFO=true", "AR=tcc -ar", "ARFLAGS=rc")
    install_targets = ("install", "MAKEINFO=true", "AR=tcc -ar", "ARFLAGS=rc")

    def configure_args(self):
        # musl is unknown to this config.sub. __UCLIBC__ is close enough for gnulib. LD=tcc skips
        # the search for a linker.
        return [
            "CC=tcc",
            "LD=tcc",
            "CFLAGS=-O2",
            "CPPFLAGS=-D__UCLIBC__",
            f"--build={self.triple()}",
            f"--host={self.triple()}",
            "--disable-nls",
        ]
