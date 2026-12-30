# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import TccPackage

from spack.package import *


class TarBoot(TccPackage):
    """GNU tar, built by tcc."""

    homepage = "https://www.gnu.org/software/tar/"
    url = "https://mirrors.kernel.org/gnu/tar/tar-1.12.tar.gz"

    license("GPL-2.0-or-later")

    version(
        "1.12",
        sha256="c6c37e888b136ccefab903c51149f4b7bd659d69d4aea21245f61053a57aa60a",
        expand=False,
    )

    depends_on("gmake-boot", type="build")

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        self.unpack("tar-1.12.tar.gz")
        with working_dir("tar-1.12"):
            install(join_path(self.package_dir, "files", "Makefile"), "Makefile")
            getdate = join_path(self.package_dir, "files", "getdate_stub.c")
            install(getdate, "lib/getdate_stub.c")
            override = join_path(self.package_dir, "files", "stat_override.c")
            self.concatenate("src/create.c", override, "src/create.c")

    def build(self, spec: Spec, prefix: Prefix) -> None:
        with working_dir("tar-1.12"):
            self.make("-f", "Makefile")

    def install(self, spec: Spec, prefix: Prefix) -> None:
        mkdirp(prefix.bin)
        install("tar-1.12/tar", prefix.bin.tar)
