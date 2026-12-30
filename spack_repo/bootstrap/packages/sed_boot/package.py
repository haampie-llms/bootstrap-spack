# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import SeedPackage

from spack.package import *


class SedBoot(SeedPackage):
    """GNU sed, built by tcc."""

    homepage = "https://www.gnu.org/software/sed/"

    license("GPL-2.0-or-later")

    seed = "sed-4.0.9"

    version("4.0.9")
