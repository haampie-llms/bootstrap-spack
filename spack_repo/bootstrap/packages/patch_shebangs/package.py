# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import SeedPackage

from spack.package import *


class PatchShebangs(SeedPackage):
    """Replaces /bin/sh in shebangs."""

    license("MIT")

    seed = "patch-shebangs-1.0"

    version("1.0")
