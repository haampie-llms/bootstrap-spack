# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import TccPackage

from spack.package import *


class GmakeBoot(TccPackage):
    """GNU make 3.82, built by tcc."""

    homepage = "https://www.gnu.org/software/make/"
    url = "https://mirrors.kernel.org/gnu/make/make-3.82.tar.bz2"

    license("GPL-3.0-or-later")

    version(
        "3.82",
        sha256="e2c1a73f179c40c71e2fe8abf8a8a0688b8499538512984da4a76958d0402966",
        expand=False,
    )

    def build(self, spec: Spec, prefix: Prefix) -> None:
        self.unpack("make-3.82.tar.bz2")
        tcc = spec["tcc"].prefix
        cc = Executable(tcc.bin.tcc)
        common = ("-I.", "-DHAVE_INTTYPES_H", "-DHAVE_SA_RESTART")
        sources = (
            ("getopt.c", ()),
            ("getopt1.c", ()),
            ("ar.c", (*common, "-Iglob", "-DHAVE_STDINT_H")),
            ("arscan.c", (*common, "-DHAVE_FCNTL_H")),
            ("commands.c", (*common, "-DFILE_TIMESTAMP_HI_RES=0")),
            ("default.c", (*common, '-DSCCS_GET="/nullop"')),
            ("dir.c", (*common, "-Iglob", "-DHAVE_DIRENT_H")),
            ("expand.c", (*common,)),
            ("file.c", (*common, "-DFILE_TIMESTAMP_HI_RES=0")),
            ("function.c", (*common, "-Dvfork=fork")),
            ("implicit.c", (*common,)),
            (
                "job.c",
                (
                    *common,
                    "-DHAVE_DUP2",
                    "-DHAVE_STRCHR",
                    "-DMAKE_JOBSERVER",
                    "-DHAVE_WAITPID",
                    "-DHAVE_SYS_WAIT_H",
                    "-Dvfork=fork",
                ),
            ),
            (
                "main.c",
                (
                    *common,
                    '-DLOCALEDIR="/fake-locale"',
                    '-DPACKAGE="fake-make"',
                    "-DHAVE_MKTEMP",
                    "-DHAVE_GETCWD",
                    "-DMAKE_JOBSERVER",
                    "-DHAVE_WAITPID",
                    "-DHAVE_SYS_WAIT_H",
                ),
            ),
            (
                "misc.c",
                (
                    *common,
                    "-DHAVE_STRERROR",
                    "-DHAVE_VPRINTF",
                    "-DHAVE_ANSI_COMPILER",
                    "-DHAVE_STDARG_H",
                ),
            ),
            ("read.c", (*common, "-Iglob", f'-DINCLUDEDIR="{tcc.include}"')),
            (
                "remake.c",
                (*common, "-DFILE_TIMESTAMP_HI_RES=0", "-DHAVE_FCNTL_H", f'-DLIBDIR="{tcc.lib}"'),
            ),
            ("rule.c", (*common,)),
            ("signame.c", (*common,)),
            ("strcache.c", (*common,)),
            ("variable.c", (*common,)),
            ("version.c", ("-I.", '-DVERSION="3.82"')),
            ("vpath.c", (*common,)),
            ("hash.c", (*common,)),
            ("remote-stub.c", (*common,)),
            ("getloadavg.c", ("-DHAVE_FCNTL_H",)),
            ("glob/fnmatch.c", ("-Iglob", "-DSTDC_HEADERS")),
            ("glob/glob.c", ("-Iglob", "-DHAVE_STRDUP", "-DHAVE_DIRENT_H")),
        )
        with working_dir("make-3.82"):
            install(join_path(self.package_dir, "files", "config.h"), "config.h")
            objects = []
            for source, flags in sources:
                name = source.split("/")[-1].replace(".c", ".o")
                cc("-c", *flags, source, "-o", name)
                objects.append(name)
            cc("-static", "-o", "make", *objects)

    def install(self, spec: Spec, prefix: Prefix) -> None:
        mkdirp(prefix.bin)
        install("make-3.82/make", prefix.bin.make)
