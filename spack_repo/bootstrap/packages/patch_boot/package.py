# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import SeedPackage

from spack.package import *


class PatchBoot(SeedPackage):
    """GNU patch, built by tcc."""

    homepage = "https://savannah.gnu.org/projects/patch/"

    license("GPL-2.0-or-later")

    seed = "patch-2.5.9"

    version("2.5.9")
