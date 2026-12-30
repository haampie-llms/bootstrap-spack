# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.packages.glibc_boot.package import GlibcBoot

from spack.package import *


class Glibc(GlibcBoot):
    """The final glibc. Its scripts use a shell that does not come from the seeds."""

    depends_on("dash", type=("build", "run"))
