# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ConfigurePackage

from spack.package import *


class Tar(ConfigurePackage):
    """GNU tar, which unlike the seed supports the pax format."""

    homepage = "https://www.gnu.org/software/tar/"
    url = "https://ftpmirror.gnu.org/tar/tar-1.35.tar.gz"

    license("GPL-3.0-or-later")

    version("1.35", sha256="14d55e32063ea9526e057fbf35fcabd53378e769787eff7919c3755b02d2b57e")

    depends_on("gcc-boot0", type="build")
    depends_on("binutils-boot0", type="build")
    depends_on("gmake", type="build")
    depends_on("grep-boot", type="build")
    depends_on("gawk-boot", type="build")
    depends_on("diffutils", type="build")
    depends_on("findutils", type="build")

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        self.replace_bin_sh("src/system.c")

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        super().setup_build_environment(env)
        # Allow running configure as root
        env.set("FORCE_UNSAFE_CONFIGURE", "1")

    def configure_args(self):
        # GCC 4.7 cannot remap the build directory in debug info
        return [
            "CC=gcc",
            "CFLAGS=-O2",
            f"--build={self.triple('musl')}",
            f"--host={self.triple('musl')}",
            "--disable-nls",
        ]
