# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import SeedPackage

from spack.package import *


class CoreutilsBoot(SeedPackage):
    """GNU coreutils, built by tcc."""

    homepage = "https://www.gnu.org/software/coreutils/"

    license("GPL-2.0-or-later")

    version("5.0")
