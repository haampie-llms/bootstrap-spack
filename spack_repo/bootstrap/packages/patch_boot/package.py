# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import TccPackage

from spack.package import *


class PatchBoot(TccPackage):
    """GNU patch, built by tcc."""

    homepage = "https://savannah.gnu.org/projects/patch/"
    url = "https://mirrors.kernel.org/gnu/patch/patch-2.5.9.tar.gz"

    license("GPL-2.0-or-later")

    version(
        "2.5.9",
        sha256="ecb5c6469d732bcf01d6ec1afe9e64f1668caba5bfdb103c28d7f537ba3cdb8a",
        expand=False,
    )

    depends_on("gmake-boot", type="build")

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        self.unpack("patch-2.5.9.tar.gz")
        with working_dir("patch-2.5.9"):
            install(join_path(self.package_dir, "files", "Makefile"), "Makefile")
            self.concatenate("config.h")
            self.concatenate("patchlevel.h")

    def build(self, spec: Spec, prefix: Prefix) -> None:
        with working_dir("patch-2.5.9"):
            self.make("-f", "Makefile")

    def install(self, spec: Spec, prefix: Prefix) -> None:
        mkdirp(prefix.bin)
        install("patch-2.5.9/patch", prefix.bin.patch)
