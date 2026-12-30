# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ConfigurePackage

from spack.package import *


class GlibcBoot(ConfigurePackage):
    """The first glibc, which is only used to build a shell for the final one."""

    homepage = "https://www.gnu.org/software/libc/"
    url = "https://ftp.gnu.org/gnu/glibc/glibc-2.44.tar.xz"

    license("LGPL-2.1-or-later")

    version("2.44", sha256="37f600f2bef3c5e8300147059568b2a2e40a7ad6ccc65ce942556d49429cc667")

    # Security fixes are not released as tarballs. See the first lines of the patch.
    patch("release-2.44.patch", when="@2.44")

    depends_on("linux-headers")
    depends_on("m4", type="build")
    depends_on("gcc-boot2", type="build")
    depends_on("binutils-boot1", type="build")
    depends_on("python", type="build")
    depends_on("bison", type="build")
    depends_on("gawk", type="build")
    depends_on("gmake", type="build")
    depends_on("grep-boot", type="build")
    depends_on("diffutils", type="build")
    depends_on("findutils", type="build")
    depends_on("sed", type="build")
    depends_on("tar", type="build")
    depends_on("xz", type="build")

    build_directory = "build"

    def configure_args(self):
        spec = self.spec
        triple = self.triple()
        return [
            f"CC={spec['gcc-boot2'].prefix.bin.gcc}",
            f"CFLAGS=-g -O2 {self.file_prefix_map} {self.debug_prefix_map}",
            f"BASH_SHELL={self.sh}",
            f"PYTHON={spec['python'].prefix.bin.join('python3')}",
            f"--build={triple}",
            f"--host={triple}",
            f"--with-headers={spec['linux-headers'].prefix.include}",
            "--enable-kernel=4.18.0",
            "--disable-nls",
            "--disable-werror",
            "--disable-profile",
            "--with-default-link=no",
        ]

    @run_after("install")
    def link_kernel_headers(self) -> None:
        # So that compilers need a single directory with system headers
        script = """\
set -e
for path in "$1"/*; do
  name=${path##*/}
  if [ ! -e "$2/$name" ]; then ln -s "$path" "$2/$name"; fi
done
"""
        headers = self.spec["linux-headers"].prefix.include
        Executable(self.sh)("-c", script, "sh", headers, self.prefix.include)
