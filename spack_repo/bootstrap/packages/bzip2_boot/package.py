# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import SeedPackage

from spack.package import *


class Bzip2Boot(SeedPackage):
    """bzip2, built by tcc."""

    homepage = "https://sourceware.org/bzip2/"

    license("bzip2-1.0.6")

    seed = "bzip2-1.0.8"

    version("1.0.8")
