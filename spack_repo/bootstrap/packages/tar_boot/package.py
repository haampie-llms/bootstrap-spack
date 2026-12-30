# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import SeedPackage

from spack.package import *


class TarBoot(SeedPackage):
    """GNU tar, built by tcc."""

    homepage = "https://www.gnu.org/software/tar/"

    license("GPL-2.0-or-later")

    seed = "tar-1.12"

    version("1.12")
