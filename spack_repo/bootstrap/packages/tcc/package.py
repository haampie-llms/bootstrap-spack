# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import SeedPackage

from spack.package import *


class Tcc(SeedPackage):
    """TinyCC and musl 1.1.24 in a single prefix, grown from the stage0-posix seed."""

    homepage = "https://bellard.org/tcc/"

    license("LGPL-2.1-or-later AND MIT")

    seed = "tcc-0.9.27"

    version("0.9.27")
