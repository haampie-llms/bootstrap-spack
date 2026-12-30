# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ConfigurePackage

from spack.package import *


class BinutilsBoot0(ConfigurePackage):
    """GNU binutils 2.30, built by tcc."""

    homepage = "https://www.gnu.org/software/binutils/"
    url = "https://ftp.gnu.org/gnu/binutils/binutils-2.30.tar.gz"

    license("GPL-3.0-or-later")

    version("2.30", sha256="8c3850195d1c093d290a716e20ebcaa72eda32abf5e3d8611154b39cff79e9ea")

    depends_on("tcc", type=("build", "link"))
    depends_on("gmake", type="build")
    depends_on("grep-boot", type="build")
    depends_on("gawk-boot", type="build")
    depends_on("diffutils", type="build")
    depends_on("m4", type="build")

    # tcc does not support directives in macro arguments
    patch("arm64-elfnn-howto.patch", when="target=aarch64:")

    @property
    def build_targets(self):
        return ["MAKEINFO=true", f"M4={self.spec['m4'].prefix.bin.m4}"]

    @property
    def install_targets(self):
        return ["install", *self.build_targets]

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        super().setup_build_environment(env)
        # The generated parsers are in the tarball, but configure insists on lex
        env.set("ac_cv_prog_lex_root", "lex.yy")
        # Libtool must create archives in one go: tcc -ar always starts from scratch
        env.set("lt_cv_sys_max_cmd_len", "131072")

    def configure_args(self):
        triple = self.triple("musl")
        return [
            "MAKEINFO=true",
            f"--build={triple}",
            f"--host={triple}",
            f"--target={triple}",
            "--enable-64-bit-bfd",
            "--enable-deterministic-archives",
            "--disable-nls",
            "--disable-werror",
            "CC=tcc",
            "LD=tcc",
            "AR=tcc -ar",
            "RANLIB=true",
            "CFLAGS=-O2",
            f"--with-sysroot={self.spec['tcc'].prefix}",
            "--disable-plugins",
            "--enable-static",
            "--disable-shared",
        ]
