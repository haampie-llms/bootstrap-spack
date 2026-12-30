# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ReplacedMakefilePackage

from spack.package import *


class GrepBoot(ReplacedMakefilePackage):
    """GNU grep 2.4: every configure script needs grep."""

    homepage = "https://www.gnu.org/software/grep/"
    url = "https://mirrors.kernel.org/gnu/grep/grep-2.4.tar.gz"

    license("GPL-2.0-or-later")

    version("2.4", sha256="a32032bab36208509466654df12f507600dfe0313feebbcd218c32a70bf72a16")

    depends_on("tcc", type=("build", "link"))
