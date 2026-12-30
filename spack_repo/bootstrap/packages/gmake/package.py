# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ConfigurePackage

from spack.package import *


class Gmake(ConfigurePackage):
    """GNU make 4.4.1, which unlike the 3.82 seed is reliable in parallel builds."""

    homepage = "https://www.gnu.org/software/make/"
    url = "https://ftpmirror.gnu.org/make/make-4.4.1.tar.gz"

    license("GPL-3.0-or-later")

    version("4.4.1", sha256="dd16fb1d67bfab79a72f5e8390735c49e3e8e70b4945a15ab1f81ddb78658fb3")

    depends_on("tcc", type=("build", "link"))
    depends_on("grep-boot", type="build")
    depends_on("gawk-boot", type="build")

    def configure_args(self):
        # There is no ar yet. No -g, since tcc cannot remap the build directory.
        return [
            "CC=tcc",
            "LD=tcc",
            "CFLAGS=-O2",
            "AR=tcc -ar",
            "ARFLAGS=cr",
            f"--build={self.triple('musl')}",
            f"--host={self.triple('musl')}",
            "--disable-nls",
            "--without-guile",
            "--disable-load",
        ]

    def build(self, spec: Spec, prefix: Prefix) -> None:
        # Does not need make
        filter_file("^AR=.*", "AR='tcc -ar'", "build.cfg")
        filter_file("^ARFLAGS=.*", "ARFLAGS='cr'", "build.cfg")
        Executable(self.sh)("./build.sh")

    def install(self, spec: Spec, prefix: Prefix) -> None:
        mkdirp(prefix.bin)
        install("make", prefix.bin.make)
        symlink("make", prefix.bin.gmake)
