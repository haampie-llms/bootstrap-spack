# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ReplacedMakefilePackage

from spack.package import *


class Diffutils(ReplacedMakefilePackage):
    """GNU diff and cmp."""

    homepage = "https://www.gnu.org/software/diffutils/"
    url = "https://mirrors.kernel.org/gnu/diffutils/diffutils-2.7.tar.gz"

    license("GPL-2.0-or-later")

    version("2.7", sha256="d5f2489c4056a31528e3ada4adacc23d498532b0af1a980f2f76158162b139d6")

    depends_on("tcc", type=("build", "link"))
    depends_on("grep-boot", type="build")
