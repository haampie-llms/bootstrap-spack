# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import ConfigurePackage

from spack.package import *


class Python(ConfigurePackage):
    """Runs the build scripts of glibc, and has only the modules that those need."""

    homepage = "https://www.python.org/"
    url = "https://www.python.org/ftp/python/3.8.20/Python-3.8.20.tar.xz"

    license("0BSD")

    version("3.8.20", sha256="6fb89a7124201c61125c0ab4cf7f6894df339a40c02833bfd28ab4d7691fafb4")

    depends_on("gcc-boot1", type="build")
    depends_on("binutils-boot0", type="build")
    depends_on("gawk-boot", type="build")
    depends_on("gmake", type="build")
    depends_on("grep-boot", type="build")
    depends_on("diffutils", type="build")
    depends_on("findutils", type="build")
    depends_on("sed", type="build")
    depends_on("tar", type="build")
    depends_on("xz", type="build")

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        super().setup_build_environment(env)
        # Set by Spack for some dependencies, and ends up in installed files
        env.unset("PKG_CONFIG_PATH")
        # Do not look for libraries in /usr
        env.set("_PYTHON_HOST_PLATFORM", f"linux-{self.spec.target.family}")

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        self.replace_bin_sh("Lib/subprocess.py")
        install(join_path(self.package_dir, "files", "Setup.local"), "Modules/Setup.local")
        # Otherwise generated from the headers in /usr/include
        mkdirp("Lib/plat-unknown")

    def configure_args(self):
        triple = self.triple("musl")
        compiler = self.spec["gcc-boot1"].prefix.bin
        return [
            f"CC={compiler.gcc}",
            f"CXX={compiler.join('g++')}",
            "CFLAGS=-O2",
            "OPT=-DNDEBUG -fwrapv",
            f"--build={triple}",
            f"--host={triple}",
            "--without-ensurepip",
            "--without-pymalloc",
            "--with-doc-strings=no",
            "--disable-ipv6",
            "--disable-shared",
        ]

    def install(self, spec: Spec, prefix: Prefix) -> None:
        # Installed files, among which .pyc files, should not have the build directory in them
        scrub = 's=$1; shift; sed -i "s|$s|/build|g" "$@"'
        script = f'set -e; set -- "$1" build/lib.*/_sysconfigdata_*.py; {scrub}'
        Executable(self.sh)("-c", script, "sh", self.stage.path)
        self.make("install", parallel=False)
        lib = prefix.lib.join("python3.8")
        script = f'set -e; rm -rf "$2/test"; set -- "$1" "$2"/config-3.8*/Makefile; {scrub}'
        Executable(self.sh)("-c", script, "sh", self.stage.path, lib)
        # Not reproducible, since it depends on reference counts
        script = 'find "$1" -name __pycache__ -prune -exec rm -rf {} +'
        Executable(self.sh)("-c", script, "sh", lib)
