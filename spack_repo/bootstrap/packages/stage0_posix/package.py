# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack.package import *


class Stage0Posix(Package):
    """An assembler, a linker, a small C compiler and a few other programs, built from a program
    of a few hundred bytes."""

    homepage = "https://github.com/oriansj/stage0-posix"
    url = "https://github.com/oriansj/stage0-posix/releases/download/Release_1.9.1/stage0-posix-1.9.1.tar.gz"

    license("GPL-3.0-or-later")

    version("1.9.1", sha256="f4fdda675de90ab034fd3467ef43cddff61b3d372f8e0e5c2d25d145f224226f")

    phases = ("build", "install")

    #: What the other packages use
    programs = (
        "M1",
        "M2-Planet",
        "blood-elf",
        "catm",
        "chmod",
        "cp",
        "hex2",
        "mkdir",
        "rm",
        "sha256sum",
        "unbz2",
        "ungz",
        "untar",
    )

    #: The C library of M2-Planet, as far as the other packages use it
    libc_files = (
        "bootstrappable.c",
        "ctype.c",
        "fcntl.c",
        "stdarg.h",
        "stddef.h",
        "stdio.c",
        "stdio.h",
        "stdlib.c",
        "string.c",
        "sys/types.h",
        "{arch}/ELF-{arch}-debug.hex2",
        "{arch}/libc-full.M1",
        "{arch}/linux/fcntl.c",
        "{arch}/linux/sys/stat.c",
        "{arch}/linux/unistd.c",
        "{arch}/{arch}_defs.M1",
    )

    @property
    def arch(self) -> str:
        return {"aarch64": "aarch64", "x86_64": "amd64"}[str(self.spec.target.family)]

    @property
    def directory(self) -> str:
        return {"aarch64": "AArch64", "x86_64": "AMD64"}[str(self.spec.target.family)]

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        env.set("ARCH", self.arch)
        env.set("BIN", join_path(self.stage.source_path, self.directory, "bin"))

    def build(self, spec: Spec, prefix: Prefix) -> None:
        # The only programs that are not built from source: kaem-optional-seed and hex0-seed
        seed = Executable(f"./bootstrap-seeds/POSIX/{self.directory}/kaem-optional-seed")
        seed(f"kaem.{self.arch}")
        kaem = Executable(f"./{self.directory}/bin/kaem")
        script = join_path(self.package_dir, "files", "kaem.kaem")
        kaem("--verbose", "--strict", "--file", script)

    def install(self, spec: Spec, prefix: Prefix) -> None:
        mkdirp(prefix.bin)
        install("kaem", prefix.bin.kaem)
        for program in self.programs:
            install(join_path(self.directory, "bin", program), prefix.bin.join(program))
        chmod = Executable(prefix.bin.chmod)
        chmod("755", prefix.bin.kaem, *(prefix.bin.join(program) for program in self.programs))
        libc = prefix.lib.M2libc
        mkdirp(join_path(libc, "sys"), join_path(libc, self.arch, "linux", "sys"))
        for name in self.libc_files:
            name = name.format(arch=self.arch)
            install(join_path("M2libc", name), join_path(libc, name))
