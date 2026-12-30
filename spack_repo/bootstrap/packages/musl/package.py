# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import BootstrapPackage

from spack.package import *


class Musl(BootstrapPackage):
    """A modern libc, static only. Contains the Linux headers, to serve as a sysroot."""

    homepage = "https://musl.libc.org/"
    url = "https://musl.libc.org/releases/musl-1.2.6.tar.gz"

    license("MIT")

    version("1.2.6", sha256="d585fd3b613c66151fc3249e8ed44f77020cb5e6c1e635a616d3f9f82460512a")

    depends_on("gcc-boot0", type="build")
    depends_on("binutils-boot0", type="build")
    depends_on("linux-headers", type="build")
    depends_on("sed", type="build")
    depends_on("tar", type="build")
    depends_on("gmake", type="build")
    depends_on("grep-boot", type="build")
    depends_on("gawk-boot", type="build")
    depends_on("diffutils", type="build")
    depends_on("findutils", type="build")

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        # Used by system() and popen()
        self.replace_bin_sh("src/process/system.c", "src/stdio/popen.c")

    def install(self, spec: Spec, prefix: Prefix) -> None:
        # The path must be ./configure, because the source directory is derived from it
        Executable(self.sh)(
            "./configure",
            "CC=gcc",
            f"--target={self.triple('musl')}",
            f"--prefix={prefix}",
            f"--syslibdir={prefix.lib}",
            "--disable-shared",
        )
        # Not the default of ${target}-ar
        binutils = spec["binutils-boot0"].prefix.bin
        tools = [f"AR={binutils.ar}", f"RANLIB={binutils.ranlib}"]
        self.make(*tools)
        self.make("install", *tools, parallel=False)
        install_tree(spec["linux-headers"].prefix.include, prefix.include)
