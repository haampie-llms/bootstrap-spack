# SPDX-License-Identifier: (Apache-2.0 OR MIT)
"""Base classes of the bootstrap packages.

These are regular Spack packages, but nothing comes from the host: the seeds and the declared
dependencies are the only things in PATH, and the build shell is the seed's.

Phases must not depend on the state of the file system, since they are also evaluated ahead of
time, into the instructions of a spec.json file."""

import os

from spack.package import *

#: Packages that exist before Spack does, newest first, which is also their order in PATH
SEEDS = (
    "dash-boot",
    "coreutils-boot",
    "bzip2-boot",
    "sed-boot",
    "tar-boot",
    "gzip-boot",
    "patch-boot",
    "gmake-boot",
    "patch-shebangs",
    "tcc",
)


class SeedPackage(Package):
    """Installed by the stage0 bootstrap, in an unhashed prefix. Never built by Spack."""

    seed = True
    has_code = False

    def install(self, spec: Spec, prefix: Prefix) -> None:
        raise InstallError(f"{self.name} is a seed, and must be registered: see README.md")


class BootstrapPackage(Package):
    phases = ("edit", "build", "install")

    for _seed in SEEDS:
        depends_on(_seed, type="build")

    @property
    def sh(self) -> str:
        return self.spec["dash-boot"].prefix.bin.sh

    @property
    def debug_prefix_map(self) -> str:
        return f"-fdebug-prefix-map={self.stage.path}=."

    def triple(self, libc: str = "gnu") -> str:
        """The -unknown- form is the one that old versions of config.sub understand."""
        return f"{self.spec.target.family}-unknown-linux-{libc}"

    def replace_bin_sh(self, *files: str) -> None:
        """Replace /bin/sh in string literals, as opposed to shebangs."""
        filter_file("/bin/sh", self.sh, *files, string=True)

    def make(self, *args: str) -> None:
        # Parallel builds with the seed's make 3.82 are not reliable
        if "gmake" in self.spec:
            exe = MakeExecutable(self.spec["gmake"].prefix.bin.make, jobs=self.module.make_jobs)
        else:
            exe = MakeExecutable(self.spec["gmake-boot"].prefix.bin.make, jobs=1)
        exe(f"SHELL={self.sh}", *args)

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        tools = {}
        for dep in self.spec.dependencies(deptype="build"):
            for node in dep.traverse(deptype="run"):
                if node.name not in SEEDS:
                    tools[node.name] = node.prefix.bin
        path = [tools[name] for name in sorted(tools)]
        path.extend(self.spec[name].prefix.bin for name in SEEDS)
        env.set("PATH", ":".join(path))
        env.set("SHELL", self.sh)
        env.set("CONFIG_SHELL", self.sh)
        # Reaches recursive makes, and overrides SHELL = /bin/sh in makefiles
        env.append_flags("MAKEFLAGS", f"SHELL={self.sh}")
        env.set("SOURCE_DATE_EPOCH", "0")
        env.set("HOME", self.stage.path)
        env.set("TMPDIR", self.stage.path)
        env.set("TERM", "dumb")
        env.set("LC_ALL", "C")

    def do_stage(self, mirror_only: bool = False) -> None:
        # Spack expects that tar detects compression, which the seed's tar 1.12 does not. This is
        # what the unpack instruction does.
        if self.stage.expanded:
            return
        self.stage.create()
        self.do_fetch(mirror_only)
        archive = self.stage.archive_file
        name = "bzip2" if archive.endswith(".bz2") else "gzip"
        decompress = self.spec[f"{name}-boot"].prefix.bin.join(name)
        tar = self.spec["tar-boot"].prefix.bin.tar
        tmp = f"{self.stage.source_path}.tmp"
        with working_dir(tmp, create=True):
            script = 'set -e; "$1" -dc "$3" > ../src.tar; "$2" -xf ../src.tar; rm -f ../src.tar'
            Executable(self.sh)("-c", script, "sh", decompress, tar, archive)
        entries = os.listdir(tmp)
        if len(entries) == 1 and os.path.isdir(join_path(tmp, entries[0])):
            os.rename(join_path(tmp, entries[0]), self.stage.source_path)
            os.rmdir(tmp)
        else:
            os.rename(tmp, self.stage.source_path)

    def patch(self) -> None:
        patch_shebangs = Executable(self.spec["patch-shebangs"].prefix.bin.join("patch-shebangs"))
        patch_shebangs(self.sh, self.stage.source_path)

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        pass

    @run_after("install")
    def finalize(self) -> None:
        # Libtool archives contain build paths, and nothing uses them
        with working_dir(self.prefix):
            Executable(self.sh)("-c", "rm -f lib/*.la lib64/*.la")
        Executable(self.spec["coreutils-boot"].prefix.bin.chmod)("-R", "u=rwX,go=rX", self.prefix)


class ReplacedMakefilePackage(BootstrapPackage):
    """Packages of which the build system needs tools that do not exist yet. They are built with
    the Makefile in the package's ``files`` directory."""

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        install(join_path(self.package_dir, "files", "Makefile"), "Makefile")

    # -f: some tarballs have a GNUmakefile, which make prefers
    def build(self, spec: Spec, prefix: Prefix) -> None:
        self.make("-f", "Makefile", f"PREFIX={prefix}")

    def install(self, spec: Spec, prefix: Prefix) -> None:
        self.make("-f", "Makefile", f"PREFIX={prefix}", "install")


class ConfigurePackage(BootstrapPackage):
    """Packages with a configure script in the release tarball: there is no autoconf."""

    phases = ("edit", "configure", "build", "install")

    #: Relative to the source directory
    build_directory = "."
    build_targets = ()
    install_targets = ("install",)

    def configure_args(self):
        return []

    def configure(self, spec: Spec, prefix: Prefix) -> None:
        # By relative path: gcc stores how configure was called in the compiler
        script = join_path(os.path.relpath(".", self.build_directory), "configure")
        with working_dir(self.build_directory, create=self.build_directory != "."):
            Executable(self.sh)(
                script,
                f"--prefix={prefix}",
                "--disable-dependency-tracking",
                f"CONFIG_SHELL={self.sh}",
                f"SHELL={self.sh}",
                *self.configure_args(),
            )

    def build(self, spec: Spec, prefix: Prefix) -> None:
        with working_dir(self.build_directory):
            self.make(*self.build_targets)

    def install(self, spec: Spec, prefix: Prefix) -> None:
        with working_dir(self.build_directory):
            self.make(*self.install_targets)
