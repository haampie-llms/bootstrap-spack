# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import SeedPackage

from spack.package import *


class GmakeBoot(SeedPackage):
    """GNU make 3.82, built by tcc."""

    homepage = "https://www.gnu.org/software/make/"

    license("GPL-3.0-or-later")

    seed = "make-3.82"

    version("3.82")
