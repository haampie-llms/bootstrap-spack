# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ReplacedMakefilePackage

from spack.package import *


class M4(ReplacedMakefilePackage):
    """GNU m4, required by the configure script of gmp."""

    homepage = "https://www.gnu.org/software/m4/"
    url = "https://mirrors.kernel.org/gnu/m4/m4-1.4.7.tar.bz2"

    license("GPL-2.0-or-later")

    version("1.4.7", sha256="a88f3ddaa7c89cf4c34284385be41ca85e9135369c333fdfa232f3bf48223213")

    depends_on("tcc", type=("build", "link"))
    depends_on("grep-boot", type="build")
