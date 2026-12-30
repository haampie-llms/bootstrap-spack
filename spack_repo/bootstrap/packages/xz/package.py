# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ConfigurePackage

from spack.package import *


class Xz(ConfigurePackage):
    """XZ Utils 5.2.5, which predates the backdoor."""

    homepage = "https://tukaani.org/xz/"
    url = "https://downloads.sourceforge.net/project/lzmautils/xz-5.2.5.tar.gz"

    license("0BSD AND LGPL-2.1-or-later AND GPL-2.0-or-later")

    version("5.2.5", sha256="f6f4910fd033078738bd82bfba4f49219d03b17eb0794eb91efbae419f4aba10")

    depends_on("gcc-boot0", type="build")
    depends_on("binutils-boot0", type="build")
    depends_on("gmake", type="build")
    depends_on("grep-boot", type="build")
    depends_on("gawk-boot", type="build")
    depends_on("diffutils", type="build")
    depends_on("findutils", type="build")

    def configure_args(self):
        # GCC 4.7 cannot remap the build directory in debug info
        return [
            "CC=gcc",
            "CFLAGS=-O2",
            f"--build={self.triple('musl')}",
            f"--host={self.triple('musl')}",
            "--disable-nls",
            "--disable-doc",
            "--disable-shared",
            "--enable-static",
            "--disable-scripts",
            "--disable-symbol-versions",
        ]
