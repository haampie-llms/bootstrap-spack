# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import EarlyPackage

from spack.package import *


class Tcc(EarlyPackage):
    """TinyCC 0.9.27 and musl 1.1.24 in a single prefix. See files/build.kaem for the steps."""

    homepage = "https://bellard.org/tcc/"
    url = "https://download-mirror.savannah.gnu.org/releases/tinycc/tcc-0.9.27.tar.bz2"

    license("LGPL-2.1-or-later AND MIT")

    version(
        "0.9.27",
        sha256="de23af78fca90ce32dff2dd45b3432b2334740bb9bb7b05bf60fdbfc396ceb9c",
        expand=False,
    )

    resource(
        name="tcc-0.9.26",
        url="https://lilypond.org/janneke/tcc/tcc-0.9.26-1147-gee75a10c.tar.gz",
        sha256="6b8cbd0a5fed0636d4f0f763a603247bc1935e206e1cc5bda6a2818bab6e819f",
        expand=False,
    )
    resource(
        name="musl",
        url="https://www.musl-libc.org/releases/musl-1.1.24.tar.gz",
        sha256="1370c9a812b2cf2a7d92802510cca0058cc37e66a7bedd70051f0a34015022a3",
        expand=False,
    )

    depends_on("tcc-cc", type="build")

    # kaem may not report that something failed: these are the first and last things it installs
    sanity_check_is_file = ["bin/tcc", "lib/libcrypt.a"]

    files = (
        "build.kaem",
        "headers.kaem",
        "hello.c",
        "musl.patch",
        "patch.c",
        "tcc-0.9.26.kaem",
        "tcc-0.9.26.patch",
        "tcc-0.9.27.kaem",
        "tcc-0.9.27.patch",
    )

    #: For a single target: file in the package, and the name build.kaem uses
    target_files = (
        ("cflags", "cflags"),
        ("headers.kaem", "headers-target.kaem"),
        ("libc-subset.kaem", "libc-subset.kaem"),
        ("libc.kaem", "libc.kaem"),
        ("libtcc1.kaem", "libtcc1.kaem"),
        ("musl.patch", "musl-target.patch"),
        ("startfiles.kaem", "startfiles.kaem"),
        ("tcc-0.9.26.patch", "tcc-0.9.26-target.patch"),
        ("tcc-0.9.27.patch", "tcc-0.9.27-target.patch"),
    )

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        super().setup_build_environment(env)
        target = {"aarch64": "ARM64", "x86_64": "X86_64"}[str(self.spec.target.family)]
        env.set("ARCH", self.arch)
        env.set("TARGET", target)
        env.set("M2LIBC", self.spec["stage0-posix"].prefix.lib.M2libc)
        env.set("TCC_CC", self.spec["tcc-cc"].prefix.lib)
        env.set("SRC", self.stage.source_path)
        env.set("PREFIX", self.prefix)

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        for name in self.files:
            install(join_path(self.package_dir, "files", name), name)
        for name, dest in self.target_files:
            install(join_path(self.package_dir, "files", str(spec.target.family), name), dest)

    # There is no separate build phase, because tcc has the paths of the installed musl in it
    def install(self, spec: Spec, prefix: Prefix) -> None:
        self.kaem("build.kaem")
