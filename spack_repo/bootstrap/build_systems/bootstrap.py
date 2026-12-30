# SPDX-License-Identifier: (Apache-2.0 OR MIT)
"""Base classes of the bootstrap packages.

These are regular Spack packages, but nothing comes from the host. The only programs that are not
built from source are the two of stage0-posix. PATH has the early tools and the declared
dependencies, and the build shell is dash.

Phases are also evaluated ahead of time, into the instructions of a spec.json file. For that,
recipes can only import spack.package, and only use what `spack lower` implements of it."""

from spack.package import *

#: What all other packages are built with, newest first, which is also their order in PATH
EARLY_TOOLS = (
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


class EarlyPackage(Package):
    """Packages that are built with the tools of stage0-posix, before there is a shell. Versions
    and resources need ``expand=False``: archives are put in the source directory, and recipes
    have to unpack them."""

    phases = ("edit", "build", "install")

    depends_on("stage0-posix", type="build")

    @property
    def arch(self) -> str:
        """What stage0-posix calls the target."""
        return {"aarch64": "aarch64", "x86_64": "amd64"}[str(self.spec.target.family)]

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        path = {dep.name: dep.prefix.bin for dep in self.spec.dependencies(deptype="build")}
        env.set("PATH", ":".join(path[name] for name in sorted(path)))

    def do_stage(self, mirror_only: bool = False) -> None:
        source_path = self.stage.source_path
        if self.stage.expanded:
            return
        self.stage.create()
        mkdirp(source_path)
        if not self.has_code:
            return
        self.do_fetch(mirror_only)
        for stage in self.stage:
            name = stage.default_fetcher.url.split("/")[-1]
            install(stage.archive_file, join_path(source_path, name))

    def tool(self, name: str) -> Executable:
        return Executable(self.spec["stage0-posix"].prefix.bin.join(name))

    def unpack(self, archive: str) -> None:
        tar, extension = archive.rsplit(".", 1)
        self.tool({"gz": "ungz", "bz2": "unbz2"}[extension])("--file", archive, "--output", tar)
        self.tool("untar")("--non-strict", "--file", tar)

    def kaem(self, script: str) -> None:
        self.tool("kaem")("--verbose", "--strict", "--file", script)

    def concatenate(self, dest: str, *files: str) -> None:
        """Dest can be one of the files. Without files, it is empty."""
        self.tool("catm")(f"{dest}.tmp", *files)
        install(f"{dest}.tmp", dest)

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        pass

    def build(self, spec: Spec, prefix: Prefix) -> None:
        pass


class TccPackage(EarlyPackage):
    """Packages that are built with tcc, before there is a shell. Make runs commands itself if
    they do not have special characters."""

    depends_on("tcc", type="build")

    def make(self, *args: str) -> None:
        MakeExecutable(self.spec["gmake-boot"].prefix.bin.make, jobs=1)(*args)

    def apply_patch(self, name: str) -> None:
        patch_exe = Executable(self.spec["patch-boot"].prefix.bin.patch)
        patch_exe("-Np1", "-i", join_path(self.package_dir, name))


class BootstrapPackage(Package):
    phases = ("edit", "build", "install")

    for _tool in EARLY_TOOLS:
        depends_on(_tool, type="build")

    @property
    def sh(self) -> str:
        # The names of shells end up in scripts, so the final packages use a clean one
        final = self.spec.dependencies("dash", deptype="build")
        return (final[0] if final else self.spec["dash-boot"]).prefix.bin.sh

    @property
    def debug_prefix_map(self) -> str:
        return f"-fdebug-prefix-map={self.stage.path}=."

    @property
    def file_prefix_map(self) -> str:
        """Since GCC 8."""
        return f"-ffile-prefix-map={self.stage.path}=."

    def triple(self, libc: str = "gnu") -> str:
        """The -unknown- form is the one that old versions of config.sub understand."""
        return f"{self.spec.target.family}-unknown-linux-{libc}"

    @property
    def dynamic_linker(self) -> str:
        """File name of glibc's dynamic linker."""
        names = {"aarch64": "ld-linux-aarch64.so.1", "x86_64": "ld-linux-x86-64.so.2"}
        return names[str(self.spec.target.family)]

    def replace_bin_sh(self, *files: str) -> None:
        """Replace /bin/sh in string literals, as opposed to shebangs."""
        filter_file("/bin/sh", self.sh, *files, string=True)

    def make(self, *args: str, parallel: bool = True) -> None:
        # Parallel builds with make 3.82 are not reliable
        if "gmake" in self.spec:
            exe = MakeExecutable(self.spec["gmake"].prefix.bin.make, jobs=self.module.make_jobs)
        else:
            exe = MakeExecutable(self.spec["gmake-boot"].prefix.bin.make, jobs=1)
        exe(f"SHELL={self.sh}", *args, parallel=parallel)

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        tools = {}
        for dep in self.spec.dependencies(deptype="build"):
            for node in dep.traverse(deptype="run"):
                if node.name not in EARLY_TOOLS:
                    tools[node.name] = node.prefix.bin
        path = [tools[name] for name in sorted(tools)]
        path.extend(self.spec[name].prefix.bin for name in EARLY_TOOLS)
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
        # Spack expects that tar detects compression, which tar 1.12 does not. This is
        # what the unpack instruction does.
        if self.stage.expanded:
            return
        self.stage.create()
        source_path = self.stage.source_path
        if not self.has_code:
            mkdirp(source_path)
            return
        self.do_fetch(mirror_only)
        for stage in self.stage:
            resource = getattr(stage, "resource", None)
            dest = join_path(source_path, resource.placement) if resource else source_path
            self._unpack(stage.archive_file, dest)

    def _unpack(self, archive: str, dest: str) -> None:
        if archive.endswith(".xz"):
            decompress = self.spec["xz"].prefix.bin.xz
        elif archive.endswith(".bz2"):
            decompress = self.spec["bzip2-boot"].prefix.bin.bzip2
        else:
            decompress = self.spec["gzip-boot"].prefix.bin.gzip
        # tar 1.12 does not support the pax format
        modern = self.spec.dependencies("tar", deptype="build")
        tar = (modern[0] if modern else self.spec["tar-boot"]).prefix.bin.tar
        script = """\
set -e
"$1" -dc "$3" > "$4.tar"
"$2" -xf "$4.tar"
rm -f "$4.tar"
set -- "$4" *
if [ $# = 2 ] && [ -d "$2" ]; then mv "$2" "$1"; cd ..; rm -rf "$1.tmp"
else cd ..; mv "$1.tmp" "$1"; fi
"""
        with working_dir(f"{dest}.tmp", create=True):
            Executable(self.sh)("-c", script, "sh", decompress, tar, archive, dest)

    def patch(self) -> None:
        patch_shebangs = Executable(self.spec["patch-shebangs"].prefix.bin.join("patch-shebangs"))
        patch_shebangs(self.sh, self.stage.source_path)

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        pass

    def build(self, spec: Spec, prefix: Prefix) -> None:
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
        self.make("-f", "Makefile", f"PREFIX={prefix}", "install", parallel=False)


class ConfigurePackage(BootstrapPackage):
    """Packages with a configure script in the release tarball: there is no autoconf."""

    phases = ("edit", "configure", "build", "install")

    #: The source directory, or a directory in it
    build_directory = "."
    configure_script = "configure"
    build_targets = ()
    install_targets = ("install",)

    def configure_args(self):
        return []

    def configure(self, spec: Spec, prefix: Prefix) -> None:
        # By relative path: gcc stores how configure was called in the compiler
        script = ("./" if self.build_directory == "." else "../") + self.configure_script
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
            self.make(*self.install_targets, parallel=False)


class GccPackage(ConfigurePackage):
    """GCC with gmp, mpfr and mpc in its source tree."""

    build_directory = "_build"
    build_targets = ("MAKEINFO=true",)
    install_targets = ("install", "MAKEINFO=true")

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        # The ones of gmp, mpfr and mpc do not know musl, and may be read-only
        for library in ("gmp", "mpfr", "mpc"):
            for script in ("config.sub", "config.guess"):
                force_remove(join_path(library, script))
                install(script, join_path(library, script))

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        super().setup_build_environment(env)
        # The configure script of gmp insists on a working lex, which only its demos use
        env.set("ac_cv_prog_lex_root", "lex.yy")


class Gcc16Package(GccPackage):
    homepage = "https://gcc.gnu.org/"
    url = "https://ftp.gnu.org/gnu/gcc/gcc-16.2.0/gcc-16.2.0.tar.xz"

    license("GPL-3.0-or-later")

    version("16.2.0", sha256="e6738e29597f733270731aa90600f37ffdc045079dfc27ec7e8192cc81085c3e")

    resource(
        name="gmp",
        url="https://ftp.gnu.org/gnu/gmp/gmp-6.3.0.tar.bz2",
        sha256="ac28211a7cfb609bae2e2c8d6058d66c8fe96434f740cf6fe2e47b000d1c20cb",
        placement="gmp",
    )
    resource(
        name="mpfr",
        url="https://ftp.gnu.org/gnu/mpfr/mpfr-4.2.2.tar.bz2",
        sha256="9ad62c7dc910303cd384ff8f1f4767a655124980bb6d8650fe62c815a231bb7b",
        placement="mpfr",
    )
    resource(
        name="mpc",
        url="https://ftp.gnu.org/gnu/mpc/mpc-1.3.1.tar.gz",
        sha256="ab642492f5cf882b74aa0cb730cd410a81edcdbec895183ce930e706c1c759b8",
        placement="mpc",
    )


class GlibcToolchainPackage(ConfigurePackage):
    """Packages that are built against the final glibc, before the final compiler exists."""

    depends_on("gcc-boot-wrapper", type="build")
    depends_on("dash", type="build")
    depends_on("gawk", type="build")
    depends_on("gmake", type="build")
    depends_on("grep-boot", type="build")
    depends_on("diffutils", type="build")
    depends_on("findutils", type="build")
    depends_on("sed", type="build")
    depends_on("tar", type="build")
    depends_on("xz", type="build")
    depends_on("glibc")

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        super().setup_build_environment(env)
        compiler = self.spec["gcc-boot-wrapper"].prefix.bin
        glibc = self.spec["glibc"].prefix
        env.set("CC", compiler.gcc)
        env.set("CXX", compiler.join("g++"))
        env.set("CFLAGS", f"-O2 {self.file_prefix_map}")
        env.set("CXXFLAGS", f"-O2 {self.file_prefix_map}")
        # The compiler was built without a libc
        env.set("C_INCLUDE_PATH", glibc.include)
        env.set("CPLUS_INCLUDE_PATH", glibc.include)
        env.set("LIBRARY_PATH", glibc.lib)

    def add_libstdcxx(self, env: EnvironmentModifications) -> None:
        """The compiler was also built without libstdc++."""
        prefix = self.spec["libstdcxx-boot1"].prefix
        env.prepend_path("CPLUS_INCLUDE_PATH", prefix.include.join(self.triple()))
        env.prepend_path("CPLUS_INCLUDE_PATH", prefix.include)
        env.set("LDFLAGS", f"-L{prefix.lib64} -L{prefix.lib}")

    def add_library(self, env: EnvironmentModifications, name: str) -> None:
        prefix = self.spec[name].prefix
        env.append_path("C_INCLUDE_PATH", prefix.include)
        env.append_path("CPLUS_INCLUDE_PATH", prefix.include)
        env.append_path("LIBRARY_PATH", prefix.lib)
