# bootstrap-spack

Builds a toolchain from [shpack](https://github.com/haampie/shpack)'s tcc + musl seed, from ordinary
`package.py` recipes, with or without Spack.

Spack evaluates the recipes of a concrete spec into a list of instructions, and writes them to
`spec.json`. That file can be installed in two ways, with the same result:

* `spack install ./spec.json`, which runs the `package.py` recipes;
* `bootstrap-spack install spec.json`, a C program that tcc can build and that follows the
  instructions. It does not need Spack or Python.

## Usage

```sh
# Generate a spec with instructions, and download its sources. SPACK is the path to spack.
bin/spack lower generate --target aarch64 -o specs/gcc-boot0-aarch64.json gcc-boot0
bin/spack lower mirror specs/gcc-boot0-aarch64.json mirror

# Install without Spack
tcc -static -o bootstrap-spack runtime/bootstrap-spack.c
./bootstrap-spack install specs/gcc-boot0-aarch64.json --store STORE --stage STAGE --mirror mirror -j8
```

The seeds (`tcc`, `dash-boot`, ...) must exist in `STORE/<name>-<version>`; shpack's kaem phase
builds them. To install with Spack, point `config:install_tree:root` to `STORE`, add the mirror, and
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

Recipes cannot inspect the file system or the output of commands in Python: that is an error when
the instructions are generated.

## Layout

* `spack_repo/bootstrap`: the recipes
* `spack-bootstrap`: Spack extension with the `spack lower` command
* `runtime`: the C program
* `specs`: generated spec files; a test checks that they are up to date
* `tests`: run with `python3 -m pytest tests`, with `SPACK_ROOT` set

## License

Apache-2.0 or MIT, except for the patches and makefiles in `spack_repo/bootstrap/packages`, which
come from shpack: see `LICENSE-shpack`.
