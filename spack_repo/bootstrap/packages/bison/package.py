# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ConfigurePackage

from spack.package import *


class Bison(ConfigurePackage):
    """GNU bison, which glibc needs."""

    homepage = "https://www.gnu.org/software/bison/"
    url = "https://ftp.gnu.org/gnu/bison/bison-3.8.2.tar.xz"

    license("GPL-3.0-or-later")

    version("3.8.2", sha256="9bba0214ccf7f1079c5d59210045227bcf619519840ebfa80cd3849cff5a5bf2")

    depends_on("m4", type=("build", "run"))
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

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        super().setup_build_environment(env)
        # The generated scanners are in the tarball, but configure insists on lex
        env.set("ac_cv_prog_lex_root", "lex.yy")

    def configure_args(self):
        triple = self.triple("musl")
        return [
            f"CC={self.spec['gcc-boot1'].prefix.bin.gcc}",
            "CFLAGS=-O2",
            f"--build={triple}",
            f"--host={triple}",
            "--disable-nls",
            "ARFLAGS=crD",
        ]
