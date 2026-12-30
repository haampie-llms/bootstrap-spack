# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import GccPackage

from spack.package import *


class GccBoot1(GccPackage):
    """GCC 9.5, built by GCC 4.7. New enough to build any later version."""

    homepage = "https://gcc.gnu.org/"
    url = "https://ftp.gnu.org/gnu/gcc/gcc-9.5.0/gcc-9.5.0.tar.xz"

    license("GPL-3.0-or-later")

    version("9.5.0", sha256="27769f64ef1d4cd5e2be8682c0c93f9887983e6cfd1a927ce5a0a2915a95cf8f")

    depends_on("musl")
    depends_on("binutils-boot0", type=("build", "run"))
    depends_on("gcc-boot0", type="build")
    depends_on("m4", type="build")
    depends_on("sed", type="build")
    depends_on("tar", type="build")
    depends_on("xz", type="build")
    depends_on("gmake", type="build")
    depends_on("grep-boot", type="build")
    depends_on("gawk-boot", type="build")
    depends_on("diffutils", type="build")
    depends_on("findutils", type="build")

    resource(
        name="gmp",
        url="https://ftpmirror.gnu.org/gmp/gmp-6.1.0.tar.bz2",
        sha256="498449a994efeba527885c10405993427995d3f86b8768d8cdf8d9dd7c6b73e8",
        placement="gmp",
    )
    resource(
        name="mpfr",
        url="https://ftpmirror.gnu.org/mpfr/mpfr-3.1.4.tar.bz2",
        sha256="d3103a80cdad2407ed581f3618c4bed04e0c92d1cf771a65ead662cc397f7775",
        placement="mpfr",
    )
    resource(
        name="mpc",
        url="https://ftpmirror.gnu.org/mpc/mpc-1.0.3.tar.gz",
        sha256="617decc6ea09889fb08ede330917a00b16809b8db88c29c31bfbb49cbf88ecc3",
        placement="mpc",
    )

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        super().setup_build_environment(env)
        # GCC passes only the older flag to the assembler
        flags = f"-O2 {self.file_prefix_map} {self.debug_prefix_map}"
        env.set("CFLAGS_FOR_TARGET", flags)
        env.set("CXXFLAGS_FOR_TARGET", flags)
        env.set("C_INCLUDE_PATH", join_path(self.stage.source_path, "mpfr", "src"))

    def configure_args(self):
        spec = self.spec
        triple = self.triple("musl")
        compiler = spec["gcc-boot0"].prefix.bin
        binutils = spec["binutils-boot0"].prefix.bin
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
            "libstdcxx-pch",
            "plugin",
        )
        return [
            "MAKEINFO=true",
            f"--build={triple}",
            f"--host={triple}",
            f"--target={triple}",
            "--enable-languages=c,c++",
            "--enable-static",
            *(f"--disable-{x}" for x in disabled),
            "--without-isl",
            f"CC={compiler.gcc}",
            f"CXX={compiler.join('g++')}",
            f"CC_FOR_BUILD={compiler.gcc}",
            f"CXX_FOR_BUILD={compiler.join('g++')}",
            "CFLAGS=-O2",
            "CXXFLAGS=-O2",
            f"--with-sysroot={spec['musl'].prefix}",
            "--with-native-system-header-dir=/include",
            f"--with-as={binutils.join('as')}",
            f"--with-ld={binutils.ld}",
        ]
