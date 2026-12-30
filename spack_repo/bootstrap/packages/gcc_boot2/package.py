# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import Gcc16Package

from spack.package import *


class GccBoot2(Gcc16Package):
    """GCC 16 for building glibc: a static program, without a libc of its own."""

    depends_on("binutils-boot1", type=("build", "run"))
    depends_on("gcc-boot1", type="build")
    depends_on("gawk", type="build")
    depends_on("gmake", type="build")
    depends_on("grep-boot", type="build")
    depends_on("diffutils", type="build")
    depends_on("findutils", type="build")
    depends_on("sed", type="build")
    depends_on("tar", type="build")
    depends_on("xz", type="build")

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        super().setup_build_environment(env)
        # Build the parts of libgcc that do not need a libc
        env.set("inhibit_libc", "true")
        # Not passed to configure, because gcc stores its arguments. The prefix map is not in
        # CFLAGS, since those are part of the checksum in cc1.
        env.set("CFLAGS", "-O2")
        env.set("CXXFLAGS", "-O2")
        env.set("CPPFLAGS", self.file_prefix_map)
        env.set("CFLAGS_FOR_TARGET", f"-O2 {self.file_prefix_map}")
        env.set("CXXFLAGS_FOR_TARGET", f"-O2 {self.file_prefix_map}")

    def configure_args(self):
        triple = self.triple()
        compiler = self.spec["gcc-boot1"].prefix.bin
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
            "libstdc++-v3",
            "libcc1",
            "fixincludes",
            "threads",
            "nls",
        )
        return [
            "MAKEINFO=true",
            f"--build={triple}",
            f"--host={triple}",
            f"--target={triple}",
            "--enable-languages=c,c++",
            *(f"--disable-{x}" for x in disabled),
            "--without-headers",
            "--without-isl",
            "--with-native-system-header-dir=/nonexistent",
            f"CC={compiler.gcc}",
            f"CXX={compiler.join('g++')}",
        ]

    @run_after("install")
    def alias_libgcc_eh(self) -> None:
        # glibc links to libgcc_eh, of which the objects are in libgcc.a in a static build
        lib = join_path(self.prefix.lib, "gcc", self.triple(), str(self.version))
        symlink("libgcc.a", join_path(lib, "libgcc_eh.a"))
