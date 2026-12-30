# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import BootstrapPackage

from spack.package import *


class LinuxHeaders(BootstrapPackage):
    """Header files of the Linux kernel."""

    homepage = "https://www.kernel.org/"
    url = "https://www.kernel.org/pub/linux/kernel/v6.x/linux-6.9.1.tar.xz"

    license("GPL-2.0-only")

    version("6.9.1", sha256="01b414ba98fd189ecd544435caf3860ae2a790e3ec48f5aa70fdf42dc4c5c04a")

    depends_on("gcc-boot0", type="build")
    depends_on("binutils-boot0", type="build")
    depends_on("sed", type="build")
    depends_on("tar", type="build")
    depends_on("xz", type="build")
    depends_on("gmake", type="build")
    depends_on("grep-boot", type="build")
    depends_on("gawk-boot", type="build")
    depends_on("diffutils", type="build")
    depends_on("findutils", type="build")

    def install(self, spec: Spec, prefix: Prefix) -> None:
        arch = "arm64" if spec.satisfies("target=aarch64:") else "x86_64"
        self.make("headers", f"ARCH={arch}", "HOSTCC=gcc")
        install_tree("usr/include", prefix.include)
