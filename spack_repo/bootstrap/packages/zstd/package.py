# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import GlibcToolchainPackage

from spack.package import *


class Zstd(GlibcToolchainPackage):
    """Static libzstd for binutils and GCC."""

    homepage = "https://facebook.github.io/zstd/"
    url = "https://github.com/facebook/zstd/archive/v1.5.7.tar.gz"

    license("BSD-3-Clause OR GPL-2.0-only")

    version("1.5.7", sha256="37d7284556b20954e56e1ca85b80226768902e2edabd3b649e9e72c0c9012ee3")

    def configure(self, spec: Spec, prefix: Prefix) -> None:
        pass

    def build(self, spec: Spec, prefix: Prefix) -> None:
        pass

    def install(self, spec: Spec, prefix: Prefix) -> None:
        targets = ("install-pc", "install-includes", "install-static")
        # The makefiles run uname, which does not exist
        self.make("-C", "lib", "UNAME=Linux", f"PREFIX={prefix}", *targets)
