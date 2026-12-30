# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import TccPackage

from spack.package import *


class DashBoot(TccPackage):
    """The first shell."""

    homepage = "http://gondor.apana.org.au/~herbert/dash/"
    url = "http://gondor.apana.org.au/~herbert/dash/files/dash-0.5.12.tar.gz"

    license("BSD-3-Clause")

    version(
        "0.5.12",
        sha256="6a474ac46e8b0b32916c4c60df694c82058d3297d8b385b74508030ca4a8f28a",
        expand=False,
    )

    depends_on("patch-boot", type="build")

    #: Made by programs that dash builds and runs with a shell
    generated = (
        "builtins.c",
        "builtins.h",
        "builtins.def",
        "init.c",
        "nodes.c",
        "nodes.h",
        "signames.c",
        "syntax.c",
        "syntax.h",
        "token.h",
        "token_vars.h",
    )

    sources = (
        "alias.c",
        "arith_yacc.c",
        "arith_yylex.c",
        "cd.c",
        "error.c",
        "eval.c",
        "exec.c",
        "expand.c",
        "histedit.c",
        "input.c",
        "jobs.c",
        "mail.c",
        "main.c",
        "memalloc.c",
        "miscbltin.c",
        "mystring.c",
        "options.c",
        "parser.c",
        "redir.c",
        "show.c",
        "trap.c",
        "output.c",
        "system.c",
        "var.c",
        "builtins.c",
        "init.c",
        "nodes.c",
        "signames.c",
        "syntax.c",
        "bltin/printf.c",
        "bltin/test.c",
        "bltin/times.c",
    )

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        self.unpack("dash-0.5.12.tar.gz")
        with working_dir("dash-0.5.12"):
            install(join_path(self.package_dir, "files", "config.h"), "config.h")
            for name in self.generated:
                install(join_path(self.package_dir, "files", name), join_path("src", name))
            self.apply_patch("drop-asm-barrier.patch")

    def build(self, spec: Spec, prefix: Prefix) -> None:
        cc = Executable(spec["tcc"].prefix.bin.tcc)
        flags = ("-DHAVE_CONFIG_H", "-I.", "-I..", "-include", "../config.h", "-DBSD=1", "-DSHELL")
        with working_dir("dash-0.5.12/src"):
            objects = []
            for source in self.sources:
                name = source.split("/")[-1].replace(".c", ".o")
                cc("-c", *flags, source, "-o", name)
                objects.append(name)
            cc("-static", "-o", "dash", *objects)

    def install(self, spec: Spec, prefix: Prefix) -> None:
        mkdirp(prefix.bin)
        install("dash-0.5.12/src/dash", prefix.bin.dash)
        install("dash-0.5.12/src/dash", prefix.bin.sh)
