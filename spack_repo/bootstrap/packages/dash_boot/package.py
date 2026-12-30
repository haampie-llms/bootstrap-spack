# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import SeedPackage

from spack.package import *


class DashBoot(SeedPackage):
    """The first shell."""

    homepage = "http://gondor.apana.org.au/~herbert/dash/"

    license("BSD-3-Clause")

    seed = "dash-0.5.12"

    version("0.5.12")
