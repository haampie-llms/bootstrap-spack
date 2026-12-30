# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.packages.glibc_boot.package import GlibcBoot

from spack.package import *


class Glibc(GlibcBoot):
    """The final glibc. It does not use the shell of the host, but dash. That is not a circular
    dependency, because dash is linked statically to glibc-boot."""

    depends_on("dash", type=("build", "run"))

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        super().edit(spec, prefix)
        self.replace_bin_sh(
            "sysdeps/posix/system.c",
            # _PATH_BSHELL: popen, wordexp, and execvp and posix_spawnp of scripts without shebang
            "sysdeps/unix/sysv/linux/paths.h",
            "libio/oldiopopen.c",
        )
