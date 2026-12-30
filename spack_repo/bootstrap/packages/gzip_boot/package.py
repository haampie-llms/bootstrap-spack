# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import SeedPackage

from spack.package import *


class GzipBoot(SeedPackage):
    """GNU gzip, built by tcc."""

    homepage = "https://www.gnu.org/software/gzip/"

    license("GPL-2.0-or-later")

    seed = "gzip-1.2.4"

    version("1.2.4")
