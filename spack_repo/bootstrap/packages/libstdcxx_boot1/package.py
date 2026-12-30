# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import GlibcToolchainPackage

from spack.package import *


class LibstdcxxBoot1(GlibcToolchainPackage):
    """Static libstdc++ for the C++ programs of the final binutils and GCC."""

    homepage = "https://gcc.gnu.org/"
    url = "https://ftp.gnu.org/gnu/gcc/gcc-16.2.0/gcc-16.2.0.tar.xz"

    license("GPL-3.0-or-later")

    version("16.2.0", sha256="e6738e29597f733270731aa90600f37ffdc045079dfc27ec7e8192cc81085c3e")

    build_directory = "build"
    configure_script = "libstdc++-v3/configure"
    build_targets = ("MAKEINFO=true",)
    install_targets = ("install", "MAKEINFO=true")

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        # Fails if the compiler has another name
        filter_file("g++ -v", "true", "libstdc++-v3/configure", string=True)
        # There is no date, and it would not be reproducible
        filter_file("date > stamp", "touch stamp", "libstdc++-v3/src/Makefile.in", string=True)

    def configure_args(self):
        triple = self.triple()
        return [
            "MAKEINFO=true",
            # Without it, functions like ceilf are not found, and missing from <cmath>
            "LIBS=-lm",
            f"--build={triple}",
            f"--host={triple}",
            "--disable-multilib",
            "--disable-nls",
            "--disable-shared",
            "--disable-libstdcxx-pch",
            f"--with-gxx-include-dir={self.prefix.include}",
        ]
