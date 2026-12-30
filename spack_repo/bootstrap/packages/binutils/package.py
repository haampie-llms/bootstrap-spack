# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import GlibcToolchainPackage

from spack.package import *


class Binutils(GlibcToolchainPackage):
    """The final binutils, dynamically linked to glibc."""

    homepage = "https://www.gnu.org/software/binutils/"
    url = "https://ftp.gnu.org/gnu/binutils/binutils-2.47.tar.xz"

    license("GPL-3.0-or-later")

    version("2.47", sha256="154ab23b60070e8f27013c22977f1129425d67d1e8acd6e13010e617811e4cff")

    depends_on("bison", type="build")
    depends_on("libstdcxx-boot1", type="build")
    depends_on("zlib-ng", type="build")
    depends_on("zstd", type="build")

    build_targets = ("MAKEINFO=true",)
    install_targets = ("install", "MAKEINFO=true")

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        super().setup_build_environment(env)
        self.add_libstdcxx(env)
        self.add_library(env, "zlib-ng")
        self.add_library(env, "zstd")
        # The generated parsers are in the tarball, but configure insists on lex
        env.set("ac_cv_prog_lex_root", "lex.yy")

    def configure_args(self):
        triple = self.triple()
        zstd = self.spec["zstd"].prefix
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
            "--disable-multilib",
            "--with-system-zlib",
            f"--with-zstd-include={zstd.include}",
            f"--with-zstd-lib={zstd.lib}",
            "--enable-compressed-debug-sections=all",
            "--enable-default-compressed-debug-sections-algorithm=zlib",
        ]
