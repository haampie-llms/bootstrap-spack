# bootstrap-spack

Builds a GCC 16.2, glibc 2.44 and binutils 2.47 toolchain from source, from ordinary `package.py`
recipes, with or without Spack. The only programs that are not built from source are the two of
[stage0-posix](https://github.com/oriansj/stage0-posix), of 229 and 618 bytes on x86_64, and 526
and 1474 bytes on aarch64.

The path is stage0-posix, [tcc_cc](https://github.com/haampie-llms/tcc_cc), tcc with musl, make,
other basic tools, a shell, GCC 4.7 and GCC 9.5, which are statically linked to musl, then glibc,
and finally a GCC that is dynamically linked to glibc.

Spack evaluates the recipes of a concrete spec into a list of instructions, and writes them to
`spec.json`. That file can be installed in two ways, with the same result:

* `spack install ./spec.json`, which runs the `package.py` recipes;
* `bootstrap-spack install spec.json`, a C program that tcc can build and that follows the
  instructions. It does not need Spack or Python.

## Usage

`spack -C config` uses the configuration of this repository, and has the `spack lower` command.

To install with Spack, on Linux:

```sh
spack -C config -c config:install_tree:root:/spack install specs/gcc-aarch64.json
```

To install without Spack, only the sources are needed, which can be downloaded on another machine:

```sh
spack -C config lower mirror specs/gcc-aarch64.json mirror
```

Then check that the sha256 of the
[stage0-posix 1.9.1](https://github.com/oriansj/stage0-posix/releases/tag/Release_1.9.1) archive,
which is also in the mirror, is `f4fdda675de90ab034fd3467ef43cddff61b3d372f8e0e5c2d25d145f224226f`:
it is the only source that the build cannot verify itself. Unpack it, copy
`specs/start-aarch64.kaem` to `after.kaem` in it, and execute the seed in that directory:

```sh
env -i REPO=$repo MIRROR=$mirror STORE=$store STAGE=$stage JOBS=8 \
  ./bootstrap-seeds/POSIX/AArch64/kaem-optional-seed kaem.aarch64
```

The variables are absolute paths of this repository, the mirror, where to install, and a directory
for builds. Use `/spack` as store to compare with the checksums of our builds, since files contain
that path. On x86_64, use `AMD64` and `kaem.amd64`. The build runs programs from the store only, and
needs `/dev/null` and `/tmp` of the host. The seed exits with 0 even after an error, so look at the
output.

`after.kaem` runs when stage0-posix has built itself. It is generated from the instructions of the
first three packages, builds the C program with tcc, and runs that to install the rest. To continue
after an error, or to install more, run the C program directly:

```sh
$stage/bootstrap-spack install specs/gcc-aarch64.json --store $store --stage $stage --mirror $mirror -j 8
```

After a change to a recipe, generate the files in `specs` again, for both targets:

```sh
spack -C config lower generate --target aarch64 -o specs/gcc-aarch64.json gcc
spack -C config lower start -o specs/start-aarch64.kaem specs/gcc-aarch64.json
```

## The spec file

It is a regular Spack spec file. Nodes have two more keys, which Spack ignores and which are not
part of the DAG hash:

* `instructions`: an opcode and quoted strings per line. `${name}` is a variable, `#` starts a
  location in the recipe.
* `sources`: where to find the archives, patches and files that the instructions refer to by sha256.

`package_hash` is the hash of the instructions without locations. So the DAG hash covers the exact
build procedure and the checksums of all sources, but not URLs, nor recipe changes that do not
affect this spec. The C program verifies all of these hashes.

To generate the instructions, recipes are loaded with another implementation of `spack.package`, in
which functions record instead of act. It only has what these recipes need. Recipes cannot import
anything else, nor inspect the file system, the environment or the output of commands: that is an
error when the instructions are generated.

## Layout

* `spack_repo/bootstrap`: the recipes
* `spack-bootstrap`: Spack extension with the `spack lower` command
* `runtime`: the C program
* `specs`: generated spec files and scripts; a test checks that they are up to date
* `WORKAROUNDS.md`: workarounds, and what would make them redundant
* `tests`: run with `python3 -m pytest tests`, with `SPACK_ROOT` set. `tests/toolchain.sh STORE`
  tests the final compiler, and `tests/checksums.sh` makes a list of checksums of what is installed

## License

Apache-2.0 or MIT, except for the patches and the files in `files` directories in
`spack_repo/bootstrap/packages`. Those have the license in the file itself, or else the license of
the package that they are for. Where that is MIT, see `LICENSE-build-files`. Several makefiles come
from [live-bootstrap](https://github.com/fosslinux/live-bootstrap).
