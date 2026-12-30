# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ConfigurePackage

from spack.package import *


class GccBoot0(ConfigurePackage):
    """GCC 4.7 (Linaro), built by tcc: the first C++ compiler."""

    homepage = "https://gcc.gnu.org/"
    url = "https://launchpadlibrarian.net/156843777/gcc-linaro-4.7-2013.11.tar.bz2"

    license("GPL-3.0-or-later")

    version(
        "4.7-2013.11", sha256="d0ea2c72ceb66d3851986840dd8962941824a2980a8aca2a800abb5b489acedf"
    )

    depends_on("tcc", type=("build", "link"))
    depends_on("binutils-boot0", type=("build", "run"))
    depends_on("gmp")
    depends_on("mpfr")
    depends_on("mpc")
    depends_on("gmake", type="build")
    depends_on("grep-boot", type="build")
    depends_on("gawk-boot", type="build")
    depends_on("diffutils", type="build")
    depends_on("findutils", type="build")
    depends_on("m4", type="build")

    # C_ALLOCA in libiberty conflicts with alloca in musl
    patch("0001-alloca.patch")
    # tcc 0.9.27 miscompiles a nested struct return on aarch64
    patch("0002-tree-ssa-ccp-spill.patch")
    # musl does not have __GLIBC_PREREQ
    patch("0003-libstdcxx-musl-glibc-prereq.patch")
    # musl does not have the ctype masks of glibc
    patch("0004-libstdcxx-generic-ctype.patch")

    build_directory = "_build"
    build_targets = ("MAKEINFO=true",)
    install_targets = ("install", "MAKEINFO=true")

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        # Debug info of libgcc contains the build directory, and cannot be disabled from outside
        filter_file("^LIBGCC2_DEBUG_CFLAGS = -g$", "LIBGCC2_DEBUG_CFLAGS =", "libgcc/Makefile.in")

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        super().setup_build_environment(env)
        # Not passed to configure, because gcc stores the arguments of configure
        env.set("CFLAGS_FOR_TARGET", f"-O2 {self.debug_prefix_map}")
        env.set("CXXFLAGS_FOR_TARGET", f"-O2 {self.debug_prefix_map}")

    def configure_args(self):
        spec = self.spec
        triple = self.triple("musl")
        disabled = (
            "shared",
            "bootstrap",
            "multilib",
            "decimal-float",
            "lto",
            "lto-plugin",
            "libatomic",
            "libgomp",
            "libitm",
            "libquadmath",
            "libsanitizer",
            "libssp",
            "libvtv",
            "threads",
            "libstdcxx-pch",
            "build-with-cxx",
            "plugin",
            "libcilkrts",
            "libmudflap",
        )
        return [
            "MAKEINFO=true",
            f"--build={triple}",
            f"--host={triple}",
            f"--target={triple}",
            "--enable-languages=c,c++",
            "--enable-static",
            *(f"--disable-{x}" for x in disabled),
            # Only C is compiled, but configure requires a C++ preprocessor
            "CC=tcc",
            "CC_FOR_BUILD=tcc",
            "CXX=tcc",
            "CXXCPP=tcc -E",
            "CFLAGS=-DHAVE_ALLOCA_H",
            f"--with-sysroot={spec['tcc'].prefix}",
            "--with-native-system-header-dir=/include",
            f"--with-gmp={spec['gmp'].prefix}",
            f"--with-mpfr={spec['mpfr'].prefix}",
            f"--with-mpc={spec['mpc'].prefix}",
            f"--with-as={spec['binutils-boot0'].prefix.bin.join('as')}",
            f"--with-ld={spec['binutils-boot0'].prefix.bin.ld}",
        ]
