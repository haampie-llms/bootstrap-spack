# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.bootstrap.build_systems.bootstrap import Gcc16Package, GlibcToolchainPackage

from spack.package import *


class Gcc(Gcc16Package, GlibcToolchainPackage):
    """The final compiler, dynamically linked to glibc, with shared runtime libraries."""

    depends_on("binutils", type=("build", "run"))
    depends_on("libstdcxx-boot1", type="build")
    depends_on("zlib-ng", type="build")
    depends_on("zstd", type="build")

    #: Directories in libstdc++-v3 with C++ sources
    libstdcxx_directories = (
        "libsupc++",
        "src",
        "src/c++11",
        "src/c++17",
        "src/c++20",
        "src/c++23",
        "src/c++26",
        "src/c++98",
        "src/experimental",
        "src/filesystem",
        "src/libbacktrace",
    )

    def edit(self, spec: Spec, prefix: Prefix) -> None:
        super().edit(spec, prefix)
        # There is no date, and it would not be reproducible
        filter_file("date > stamp", "touch stamp", "libstdc++-v3/src/Makefile.in", string=True)
        # The headers of libstdcxx-boot1 have the same include guards as those of the libstdc++
        # that is being built, so that one should only see glibc's. See also GCC bug 100017.
        include = spec["glibc"].prefix.include
        reset = f"CPLUS_INCLUDE_PATH = {include}\nexport CPLUS_INCLUDE_PATH\n"
        makefiles = [f"libstdc++-v3/{x}/Makefile.in" for x in self.libstdcxx_directories]
        filter_file("^AM_CXXFLAGS = ", f"{reset}AM_CXXFLAGS = ", *makefiles)
        makefile = "libstdc++-v3/include/Makefile.in"
        filter_file("^PCHFLAGS = ", f"{reset}PCHFLAGS = ", makefile)
        # Configure scripts of gmp rely on implicit declarations, an error since GCC 14
        script = """\
set -e
cat > "$1" <<EOF
#!$2
exec $3 "\\$@" -Wno-error=implicit-function-declaration
EOF
chmod 755 "$1"
"""
        compiler = spec["gcc-boot-wrapper"].prefix.bin.gcc
        Executable(self.sh)("-c", script, "sh", self.relaxed_cc, self.sh, compiler)

    @property
    def relaxed_cc(self) -> str:
        return join_path(self.stage.path, "cc-relaxed")

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        super().setup_build_environment(env)
        self.add_libstdcxx(env)
        self.add_library(env, "zlib-ng")
        self.add_library(env, "zstd")
        # Not passed to configure, because gcc stores its arguments. The prefix map is not in
        # CFLAGS, since those are part of the checksum in cc1.
        env.set("CC", self.relaxed_cc)
        env.set("CFLAGS", "-O2")
        env.set("CXXFLAGS", "-O2")
        env.set("CPPFLAGS", self.file_prefix_map)
        # The new compiler does not have its specs file yet when it builds the libraries
        lib = self.spec["glibc"].prefix.lib
        target = (
            f"-B{lib} -L{lib} -Wl,-rpath,{lib} -Wl,--dynamic-linker={lib}/{self.dynamic_linker}"
        )
        env.set("CFLAGS_FOR_TARGET", f"-g -O2 {target} {self.file_prefix_map}")
        env.set("CXXFLAGS_FOR_TARGET", f"-g -O2 {target} {self.file_prefix_map}")
        env.set("LDFLAGS_FOR_TARGET", target)

    def configure_args(self):
        spec = self.spec
        triple = self.triple()
        binutils = spec["binutils"].prefix.bin
        zstd = spec["zstd"].prefix
        disabled = (
            "bootstrap",
            "multilib",
            "werror",
            "nls",
            "canonical-system-headers",
            "plugin",
        )
        return [
            "MAKEINFO=true",
            f"--build={triple}",
            f"--host={triple}",
            f"--target={triple}",
            "--enable-languages=c,c++",
            "--enable-shared",
            "--enable-threads=posix",
            "--enable-__cxa_atexit",
            *(f"--disable-{x}" for x in disabled),
            "--without-isl",
            f"--with-native-system-header-dir={spec['glibc'].prefix.include}",
            f"--with-as={binutils.join('as')}",
            f"--with-ld={binutils.ld}",
            "--with-system-zlib",
            f"--with-zstd-include={zstd.include}",
            f"--with-zstd-lib={zstd.lib}",
        ]

    @run_after("install")
    def write_specs(self) -> None:
        # Makes gcc use glibc and binutils without wrappers. Appended to the builtin specs, since
        # a partial file disables -march=native.
        script = """\
set -e
prefix=$1 specs=$2 glibc=$3 ldso=$4 binutils=$5
libdir=
for dir in "$prefix/lib" "$prefix/lib64"; do
  if [ -e "$dir/libgcc_s.so.1" ]; then libdir=$dir; fi
done
[ -n "$libdir" ]
builtin=$("$prefix/bin/gcc" -dumpspecs)
cat > "$specs" <<EOF
$builtin

*startfile_prefix_spec:
$glibc/lib/

*link:
+ %{!static:%{!static-pie:--dynamic-linker $glibc/lib/$ldso}}

*link_libgcc:
+ -rpath $glibc/lib -L$libdir -rpath $libdir

*self_spec:
+ -B$binutils/bin/

EOF
"""
        spec = self.spec
        lib = join_path(self.prefix.lib, "gcc", self.triple(), str(self.version))
        Executable(self.sh)(
            *("-c", script, "sh", self.prefix, join_path(lib, "specs"), spec["glibc"].prefix),
            *(self.dynamic_linker, spec["binutils"].prefix),
        )
