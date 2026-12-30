# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import BootstrapPackage

from spack.package import *


class GccBootWrapper(BootstrapPackage):
    """Makes gcc-boot2 use the final glibc."""

    homepage = "https://gcc.gnu.org/"
    has_code = False

    license("Apache-2.0 OR MIT")

    version("1")

    depends_on("gcc-boot2", type=("build", "run"))
    depends_on("binutils-boot1", type=("build", "run"))
    depends_on("dash", type=("build", "run"))
    depends_on("glibc")

    def install(self, spec: Spec, prefix: Prefix) -> None:
        mkdirp(prefix.bin)
        glibc = spec["glibc"].prefix.lib
        script = """\
set -e
cat > "$1" <<EOF
#!$2
exec $3 -B$4 -Wl,-dynamic-linker,$4/$5 -Wl,-rpath,$4 "\\$@"
EOF
chmod 755 "$1"
"""
        for name in ("gcc", "g++"):
            compiler = spec["gcc-boot2"].prefix.bin.join(name)
            Executable(self.sh)(
                *("-c", script, "sh", prefix.bin.join(name)),
                *(self.sh, compiler, glibc, self.dynamic_linker),
            )
