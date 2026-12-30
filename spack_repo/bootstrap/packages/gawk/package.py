# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ConfigurePackage

from spack.package import *


class Gawk(ConfigurePackage):
    """GNU awk."""

    homepage = "https://www.gnu.org/software/gawk/"
    url = "https://ftp.gnu.org/gnu/gawk/gawk-5.3.1.tar.xz"

    license("GPL-2.0-or-later")

    version("5.3.1", sha256="694db764812a6236423d4ff40ceb7b6c4c441301b72ad502bb5c27e00cd56f78")

    depends_on("gcc-boot1", type="build")
    depends_on("binutils-boot0", type="build")
    depends_on("gawk-boot", type="build")
    depends_on("gmake", type="build")
    depends_on("grep-boot", type="build")
    depends_on("diffutils", type="build")
    depends_on("findutils", type="build")
    depends_on("sed", type="build")
    depends_on("tar", type="build")
    depends_on("xz", type="build")

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        self.replace_bin_sh("builtin.c", "io.c")

    def configure_args(self):
        return [
            f"CC={self.spec['gcc-boot1'].prefix.bin.gcc}",
            "CFLAGS=-O2",
            "MAKEINFO=true",
            f"--build={self.triple('musl')}",
            f"--host={self.triple('musl')}",
            "--disable-nls",
            "--disable-mpfr",
            "--disable-extensions",
            "--without-libsigsegv-prefix",
        ]
