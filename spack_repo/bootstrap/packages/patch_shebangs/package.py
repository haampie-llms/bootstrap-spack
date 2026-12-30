# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import TccPackage

from spack.package import *


class PatchShebangs(TccPackage):
    """Replaces /bin/sh in shebangs."""

    license("MIT")

    version("1.0")

    has_code = False

    def build(self, spec: Spec, prefix: Prefix) -> None:
        source = join_path(self.package_dir, "files", "patch-shebangs.c")
        install(source, "patch-shebangs.c")
        cc = Executable(spec["tcc"].prefix.bin.tcc)
        cc("-static", "-o", "patch-shebangs", "patch-shebangs.c")

    def install(self, spec: Spec, prefix: Prefix) -> None:
        mkdirp(prefix.bin)
        install("patch-shebangs", prefix.bin.join("patch-shebangs"))
