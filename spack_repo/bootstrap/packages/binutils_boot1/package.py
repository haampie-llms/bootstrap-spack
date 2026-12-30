# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ConfigurePackage

from spack.package import *


class BinutilsBoot1(ConfigurePackage):
    """GNU binutils, built by GCC 9.5: static, and used to build glibc."""

    homepage = "https://www.gnu.org/software/binutils/"
    url = "https://ftp.gnu.org/gnu/binutils/binutils-2.47.tar.xz"

    license("GPL-3.0-or-later")

    version("2.47", sha256="154ab23b60070e8f27013c22977f1129425d67d1e8acd6e13010e617811e4cff")

    depends_on("gcc-boot1", type="build")
    depends_on("binutils-boot0", type="build")
    depends_on("gawk", type="build")
    depends_on("gmake", type="build")
    depends_on("grep-boot", type="build")
    depends_on("diffutils", type="build")
    depends_on("findutils", type="build")
    depends_on("sed", type="build")
    depends_on("tar", type="build")
    depends_on("xz", type="build")

    build_targets = ("MAKEINFO=true",)
    install_targets = ("install", "MAKEINFO=true")

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        super().setup_build_environment(env)
        # The generated parsers are in the tarball, but configure insists on lex
        env.set("ac_cv_prog_lex_root", "lex.yy")

    def configure_args(self):
        triple = self.triple("musl")
        compiler = self.spec["gcc-boot1"].prefix.bin
        return [
            "MAKEINFO=true",
            f"--build={triple}",
            f"--host={triple}",
            f"--target={triple}",
            "--enable-64-bit-bfd",
            "--enable-deterministic-archives",
            "--disable-nls",
            "--disable-werror",
            "--disable-gprofng",
            "--enable-static",
            "--disable-shared",
            f"CC={compiler.gcc}",
            f"CXX={compiler.join('g++')}",
            "CFLAGS=-O2",
            "CXXFLAGS=-O2",
            "--with-sysroot=/",
        ]
