# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import EarlyPackage

from spack.package import *


class TccCc(EarlyPackage):
    """A C compiler that is just good enough to compile tcc."""

    homepage = "https://github.com/haampie-llms/tcc_cc"
    url = "https://github.com/haampie-llms/tcc_cc/releases/download/v0.1.0/tcc_cc-0.1.0.tar.gz"

    license("MIT")

    version(
        "0.1.0",
        sha256="bf51b48b0bc00e729bb4d71d5df9f376451a7131b70a096cc678bfdcdff45ab5",
        expand=False,
    )

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        super().setup_build_environment(env)
        stage0 = self.spec["stage0-posix"].prefix
        source = join_path(self.stage.source_path, "tcc_cc-0.1.0")
        env.set("ARCH", self.arch)
        env.set("TOOLS", stage0.bin)
        env.set("M2LIBC", stage0.lib.M2libc)
        env.set("SRC", join_path(source, "src"))
        env.set("OUT", join_path(source, "out"))

    def build(self, spec: Spec, prefix: Prefix) -> None:
        self.unpack("tcc_cc-0.1.0.tar.gz")
        self.kaem("tcc_cc-0.1.0/build.kaem")

    def install(self, spec: Spec, prefix: Prefix) -> None:
        mkdirp(prefix.bin, prefix.lib)
        with working_dir("tcc_cc-0.1.0"):
            install("out/bin/tcc_cc", prefix.bin.tcc_cc)
            install("out/bin/stack_c", prefix.bin.stack_c)
            # The C library, and the start of the output of stack_c
            install("src/stdlib.c", prefix.lib.join("stdlib.c"))
            install("src/sys_syscall.h", prefix.lib.join("sys_syscall.h"))
            intro = f"stack_c_intro_{self.arch}.M1"
            install(join_path("src", intro), prefix.lib.join(intro))
