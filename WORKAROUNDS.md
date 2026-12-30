# Workarounds

What we do differently than one would expect, and what would make that redundant. When you add a
workaround, add it here, and when you update a package, look here for what can be removed.

## Spack

| Workaround | Reason | Redundant when |
|---|---|---|
| `lower generate` patches `using_libc_compatibility` (`cmd/lower.py`) | The solver selects the libc of the host for our `glibc` ([#7](https://github.com/haampie-llms/bootstrap-spack/issues/7)) | Spack can concretize without the libc of the host, or uses the libc that the compiler depends on |
| `packages::` in `config/packages.yaml`, which also repeats the default permissions | Externals and preferences of the machine change the result | Spack can ignore other configuration scopes for one command |
| `BootstrapPackage.do_stage` and `_unpack` | Spack runs `tar` such that it detects compression, which tar 1.12 does not | Spack unpacks sources in Python, or decompresses separately |
| `expand = False` in `EarlyPackage` | Spack needs `tar` before we have built one | same |
| `python` unsets `PKG_CONFIG_PATH` | Spack sets it depending on which directories dependencies have. It ends up in installed files, and the instructions do not have it | Spack does not set it for these packages |
| `allow_sgid: false` in `config/config.yaml` | Spack sets the setgid bit on directories, the C program does not ([#5](https://github.com/haampie-llms/bootstrap-spack/issues/5)) | It is not the default in Spack |

## stage0-posix

| Workaround | Reason | Redundant when |
|---|---|---|
| `kaem.kaem` builds `kaem` again with a higher `MAX_ARRAY` | 512 arguments is not enough for the object files of musl | The limit is higher in a release |
| `stage0_posix` installs files of M2libc one by one | `cp` cannot copy directories | `cp` can, or the C program does it |
| Permissions are set after installation in the C program | `cp` creates files with mode 600 ([#5](https://github.com/haampie-llms/bootstrap-spack/issues/5)) | `cp` keeps permissions, or the recipes of `tcc_cc` and `tcc` set them |
| `tests/start.sh` looks for the installed package | The seed exits with 0 after errors ([#8](https://github.com/haampie-llms/bootstrap-spack/issues/8)) | The seed returns the exit status |
| `bzip2_boot` unpacks with `gzip-boot` | `ungz` fails on this archive, for an unknown reason | `ungz` is fixed |
| `tcc_cc.c` avoids some C, see its README | M2-Planet 1.13.1 compiles it incorrectly | A release of M2-Planet with fixes |

## tcc

| Workaround | Reason | Redundant when |
|---|---|---|
| tcc 0.9.26 is built before 0.9.27 | `tcc_cc` compiles 0.9.26 | `tcc_cc` can compile a newer tcc |
| `tcc/files/**/tcc-*.patch` | Bugs and missing features: static linking, `va_list` and `alloca` on aarch64, `ldmxcsr`. The patches have a list | A newer tcc has them. To be checked for each of them: 0.9.27 is from 2017 |
| `tcc/files/**/musl.patch` | tcc cannot assemble for aarch64, and does not support `static` in array parameters | A newer tcc has these |
| `tcc/files/patch.c` | There is no `patch` yet | stage0-posix has one that supports unified diffs |
| `binutils_boot0/arm64-elfnn-howto.patch` | tcc does not support directives in macro arguments | tcc does |
| `gcc_boot0/0002-tree-ssa-ccp-spill.patch` | tcc 0.9.27 miscompiles a nested struct return on aarch64 | It is fixed in tcc |
| `dash_boot/drop-asm-barrier.patch` | tcc does not support inline assembly for aarch64 | tcc does |
| `lt_cv_sys_max_cmd_len` in `binutils_boot0`, `ARFLAGS` in `findutils` and `gmake` | `tcc -ar` cannot add to an existing archive | tcc can, or binutils is built without libtool |
| `gmp` is configured for an unknown CPU | tcc cannot build its assembly | `gmp` is built by GCC |
| `HAVE_ALLOCA_H` in `gmp`, `mpfr`, `mpc` and `gcc_boot0` | They only use `alloca.h` with GCC | same |

## Old packages

| Workaround | Reason | Redundant when |
|---|---|---|
| Makefiles in `files` of the early packages, and commands in `gmake_boot` and `dash_boot` | `configure` needs a shell, `sed`, `grep` and more, which do not exist yet | Never entirely. Packages after `dash-boot` might be able to use `configure` |
| Generated files in `dash_boot/files`, `getdate` in `coreutils_boot/touch-getdate.patch` | Generating them needs a shell or `bison` | A first shell exists that can be built without generated files |
| `ls-strcmp`, `expr-strcmp`, `sort-locale`, `mbstate` and `tac-uint64` patches of `coreutils_boot` | According to their descriptions, for the libc of mes and for tcc without `uint64_t` | **Maybe already**: this chain does not use mes, and musl has these. To be tested |
| `coreutils_boot/getline-glibc-guard.patch` | Assumes glibc if `__GLIBC__` is not defined | A newer coreutils |
| `-j1` with `gmake-boot` | Parallel builds with make 3.82 are not reliable | Fewer packages before `gmake` |
| `__UCLIBC__` and a `gnu` triple in `findutils` | `config.sub` and gnulib do not know musl | A newer findutils, or built with GCC |
| `gcc_boot0/0001-alloca.patch`, `0003` and `0004` | GCC 4.7 does not know musl | GCC 9.5 can be built without 4.7. It needs a C++98 compiler |
| `GccPackage.edit` replaces `config.sub` and `config.guess` | Those of gmp, mpfr and mpc do not know musl | Newer versions of them in `gcc_boot1` |
| `ac_cv_prog_lex_root` in `binutils*`, `bison` and `GccPackage` | `configure` insists on `lex`, which is only used to change files that releases already have | `flex` is in the chain, or upstream fixes it |

## glibc and GCC

| Workaround | Reason | Redundant when |
|---|---|---|
| `glibc_boot/release-2.44.patch` | Security fixes are not released as tarballs | glibc 2.45 |
| `ldd.bash.in`: quotes around `@RTLD@` | On x86_64, glibc replaces the path with ones in `lib64` ([#4](https://github.com/haampie-llms/bootstrap-spack/issues/4)) | The dynamic linker is in `lib64`, or glibc does not assume it |
| `ldd.bash.in`: `$"text"` replaced by `"text"` | dash does not support it | dash does, or `ldd` runs with bash |
| `CPLUS_INCLUDE_PATH` is reset in makefiles of libstdc++ in `gcc` | It finds headers of `libstdcxx-boot1` ([GCC bug 100017](https://gcc.gnu.org/bugzilla/show_bug.cgi?id=100017)) | The bug is fixed, or `gcc-boot2` has its own libstdc++ |
| `cc-relaxed` in `gcc` | `configure` of gmp uses implicit declarations, an error since GCC 14 | A newer gmp |
| `date > stamp` replaced in `gcc` and `libstdcxx_boot1` | There is no `date`, and it is not reproducible | `date` is available, and upstream uses `SOURCE_DATE_EPOCH` |
| `libstdcxx_boot1`: `g++ -v` replaced, `LIBS=-lm` | `configure` fails if the compiler has another name, and does not find functions like `ceilf` | libstdc++ is built as part of `gcc-boot2` |
| `libgcc_eh.a` symlink in `gcc_boot2` | glibc links to it, but a static GCC does not have it | glibc does not need it |
| `write_specs` in `gcc` | GCC does not have options for the dynamic linker and rpath of glibc | It has. Spack itself does this too |

## Reproducibility

| Workaround | Reason | Redundant when |
|---|---|---|
| `LIBGCC2_DEBUG_CFLAGS` in `gcc_boot0`, `CFLAGS` without `-g` in early packages | GCC 4.7 and tcc cannot remap the build directory in debug info | Built by GCC 8 or later |
| `CPPFLAGS` has the prefix map in `gcc` and `gcc_boot2` | `CFLAGS` are part of a checksum in `cc1` | GCC does not include it |
| `python`: build directory replaced in `_sysconfigdata` and `Makefile` | They record how Python was built | Python has an option for it |
| `python`: `__pycache__` removed | `.pyc` files depend on reference counts | Python 3.14 or later might be reproducible. To be checked |
| `.la` files removed | They have build paths, and are not needed | Packages do not install them |

## Sources

| Workaround | Reason | Redundant when |
|---|---|---|
| tcc 0.9.27 from the mirrors of Savannah, and sources cached in CI | Servers are down now and then ([#6](https://github.com/haampie-llms/bootstrap-spack/issues/6)) | We publish all sources ourselves |
