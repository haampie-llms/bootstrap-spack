# bootstrap-spack

Builds a GCC 16.2, glibc 2.44 and binutils 2.47 toolchain from
[shpack](https://github.com/haampie/shpack)'s tcc + musl seed, from ordinary `package.py` recipes,
with or without Spack. The path is tcc, GCC 4.7 and GCC 9.5, which are statically linked to musl,
then glibc, and finally a GCC that is dynamically linked to glibc.

Status: work in progress. Up to GCC 4.7, installs with and without Spack have been verified to be
identical on aarch64. The packages from GCC 16 and glibc onwards have not been built successfully
yet, and nothing has been built on x86_64.

Spack evaluates the recipes of a concrete spec into a list of instructions, and writes them to
`spec.json`. That file can be installed in two ways, with the same result:

* `spack install ./spec.json`, which runs the `package.py` recipes;
* `bootstrap-spack install spec.json`, a C program that tcc can build and that follows the
  instructions. It does not need Spack or Python.

## Usage

```sh
# Generate a spec with instructions, and download its sources. SPACK is the path to spack.
bin/spack lower generate --target aarch64 -o specs/gcc-aarch64.json gcc
bin/spack lower mirror specs/gcc-aarch64.json mirror

# Build the seeds, from a clean checkout of shpack that has its distfiles. The m2-tcc_cc branch of
# https://github.com/haampie-llms/shpack has no generated compiler output in it.
bin/spack -c config:install_tree:root:STORE lower seeds specs/gcc-aarch64.json SHPACK
(cd SHPACK/seed && ./bootstrap-seeds/POSIX/AArch64/kaem-optional-seed kaem.aarch64)

# Install without Spack, with the tcc that was just built
tcc -static -o bootstrap-spack runtime/bootstrap-spack.c
./bootstrap-spack install specs/gcc-aarch64.json --store STORE --stage STAGE --mirror mirror -j8
```

The seeds are `tcc` (with musl), `dash-boot`, and the tools in between. They are built by shpack's
kaem scripts, since there is no shell yet. `spack lower seeds` modifies these scripts such that all
packages end up in the prefixes that Spack uses by default.

To install with Spack, set `config:install_tree:root` to the same `STORE`, add the mirror, and
register the seeds with `bin/spack lower register-seeds FILE`.

## The spec file

It is a regular Spack spec file. Nodes have three more keys, which Spack ignores and which are not
part of the DAG hash:

* `instructions`: an opcode and quoted strings per line. `${name}` is a variable, `#` starts a
  location in the recipe.
* `sources`: where to find the archives, patches and files that the instructions refer to by sha256.
* `seed`: the package is not built.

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
* `specs`: generated spec files; a test checks that they are up to date
* `tests`: run with `python3 -m pytest tests`, with `SPACK_ROOT` set

## License

Apache-2.0 or MIT, except for the patches and makefiles in `spack_repo/bootstrap/packages`, which
come from shpack: see `LICENSE-shpack`. The glibc patch consists of changes from glibc's release
branch, and has the license of glibc (LGPL-2.1-or-later for most files).
