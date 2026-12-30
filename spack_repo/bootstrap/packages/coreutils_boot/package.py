# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import TccPackage

from spack.package import *


class CoreutilsBoot(TccPackage):
    """GNU coreutils, built by tcc."""

    homepage = "https://www.gnu.org/software/coreutils/"
    url = "https://mirrors.kernel.org/gnu/coreutils/coreutils-5.0.tar.bz2"

    license("GPL-2.0-or-later")

    version(
        "5.0",
        sha256="c25b36b8af6e0ad2a875daf4d6196bd0df28a62be7dd252e5f99a4d5d7288d95",
        expand=False,
    )

    depends_on("gmake-boot", type="build")
    depends_on("patch-boot", type="build")

    patch_files = (
        "getline-glibc-guard.patch",
        "modechange.patch",
        "mbstate.patch",
        "ls-strcmp.patch",
        "touch-getdate.patch",
        "touch-dereference.patch",
        "tac-uint64.patch",
        "expr-strcmp.patch",
        "sort-locale.patch",
        "uniq-fopen.patch",
    )

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        self.unpack("coreutils-5.0.tar.bz2")
        with working_dir("coreutils-5.0"):
            install(join_path(self.package_dir, "files", "Makefile"), "Makefile")
            install("lib/fnmatch_.h", "lib/fnmatch.h")
            install("lib/ftw_.h", "lib/ftw.h")
            install("lib/search_.h", "lib/search.h")
            self.concatenate("config.h")
            # These are generated files
            force_remove("src/dircolors.h")
            install("src/true.c", "src/false.c")
            filter_file("true", "false", "src/false.c", string=True)
            filter_file("success", "failure", "src/false.c", string=True)
            filter_file("(EXIT_SUCCESS)", "(EXIT_FAILURE)", "src/false.c", string=True)
            for name in self.patch_files:
                self.apply_patch(name)

    def build(self, spec: Spec, prefix: Prefix) -> None:
        with working_dir("coreutils-5.0"):
            self.make("-f", "Makefile", f"PREFIX={prefix}")

    def install(self, spec: Spec, prefix: Prefix) -> None:
        mkdirp(prefix.bin)
        with working_dir("coreutils-5.0"):
            self.make("-f", "Makefile", f"PREFIX={prefix}", "install")
