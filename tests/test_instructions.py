# SPDX-License-Identifier: (Apache-2.0 OR MIT)
import os
import pathlib
import subprocess
import sys
import textwrap

import pytest

import spack.util.filesystem as fs
from spack.extensions.bootstrap import build_ir as ir


@pytest.fixture
def replay(runtime: str):
    def _replay(text: str, cwd: pathlib.Path, **variables: str):
        path = cwd / "instructions"
        path.write_text(text, encoding="utf-8")
        args = [f"{k}={v}" for k, v in variables.items()]
        return subprocess.run(
            [runtime, "replay", str(path), *args],
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
        )

    return _replay


def test_quote():
    assert ir.quote('a\n"$x"\\') == '"a\\n\\"$$x\\"\\\\"'
    assert ir.quote(os.path.join(ir.variable("prefix"), "lib")) == '"${prefix}/lib"'
    with pytest.raises(ir.Unsupported, match="above a variable"):
        ir.quote(os.path.dirname(ir.variable("prefix")))


def test_strings_roundtrip(tmp_path: pathlib.Path, replay):
    content = 'exec_prefix=${prefix}/bin\n\t"quoted" \\n $$ é'
    tracer = ir.Tracer()
    tracer.emit("write", "f", content + ir.variable("jobs"))
    result = replay("\n".join(tracer.lines), tmp_path, jobs="$2")
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "f").read_text(encoding="utf-8") == content + "$2"


@pytest.mark.parametrize(
    "regex,repl",
    [
        (r"^CC\s*=.*$", "CC = cc"),
        (r"^(SFLAGS *=.*)$", r"\1 -fPIC"),
        (r"\s*$", "!"),  # also matches the newline
        (r"[^)]+", "x"),
        (r"-O[0-3]?", "-O0"),
        (r"[]^[-]", "_"),
        (r"[\^-]", "_"),
        (r"[^\^\]-]", "_"),
        (r"[^\n]", "_"),
        (r"x*", "-"),
        (r"\$\(CC\)", "a\\b"),
    ],
)
def test_filter_is_like_python(regex: str, repl: str, tmp_path: pathlib.Path, replay):
    text = "CC = gcc\nSFLAGS = -O2 -O\n\n  a) [x^y]-xx  \n$(CC) xxabx"
    python, runtime = tmp_path / "python", tmp_path / "runtime"
    python.write_text(text, encoding="utf-8")
    runtime.write_text(text, encoding="utf-8")
    fs.filter_file(regex, repl, str(python))
    tracer = ir.Tracer()
    tracer.filter_file(regex, repl, "runtime")
    result = replay("\n".join(tracer.lines), tmp_path)
    assert result.returncode == 0, result.stderr
    assert runtime.read_text(encoding="utf-8") == python.read_text(encoding="utf-8")


@pytest.mark.parametrize("regex", ["a|ab", "a*?", "(?i)a", r"a\b", "(ab)*", "a$b", "(?=a)"])
def test_regex_without_posix_equivalent(regex: str):
    with pytest.raises(ir.Unsupported):
        ir.posix_regex(regex)


def run_recipe(body: str, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> list:
    """Run f(prefix) of a recipe, and return the instructions."""
    text = "from spack.package import *\n\ndef f(prefix):\n" + textwrap.indent(body, "    ")
    (tmp_path / "recipe.py").write_text(text, encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    tracer = ir.Tracer()
    ir.Recipes(tracer.package_api()).load("recipe").f(ir.SymbolicPath(ir.variable("prefix")))
    assert "recipe" not in sys.modules
    return [line for line in tracer.lines if not line.startswith("#")]


def test_recorded_functions(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch):
    body = """\
mkdirp(prefix.bin, f"{prefix}/lib")
with working_dir("sub"):
    install("a", prefix.bin.join("b-c"))
symlink("b-c", join_path(prefix, "bin", "d"))
Executable("sh")("-c", "x")
MakeExecutable(prefix.bin.make, jobs=2)("all")
MakeExecutable("make", jobs=2)("install", parallel=False)
force_remove("a", "b")
install_tree("include", prefix.include)
"""
    assert run_recipe(body, tmp_path, monkeypatch) == [
        'mkdirp "${prefix}/bin" "${prefix}/lib"',
        'cwd "${src}/sub"',
        'install "a" "${prefix}/bin/b-c"',
        'cwd "${src}"',
        'symlink "b-c" "${prefix}/bin/d"',
        'run "sh" "-c" "x"',
        'run "${prefix}/bin/make" "-j${jobs}" "all"',
        'run "make" "-j1" "install"',
        'remove-f "a" "b"',
        'install-tree "include" "${prefix}/include"',
    ]


@pytest.mark.parametrize(
    "body",
    [
        "import os",
        "from os import environ",
        "import spack.package",
        "from spack.util.filesystem import install",
        "open('f')",
        "eval('1')",
        "Executable('gcc')('--version', output=str)",
        "install('*.h', prefix.include)",
        "filter_file('a', lambda m: 'b', 'f')",
        # The value of a prefix is unknown
        "'gcc' in prefix",
        "prefix.bin.split('/')",
        "prefix.startswith('/usr')",
        "prefix[1:]",
        "prefix.replace('a', 'b')",
        "sorted([prefix.bin, prefix.lib])",
    ],
)
def test_rejected_in_recipes(body: str, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch):
    with pytest.raises(ir.Unsupported):
        run_recipe(body, tmp_path, monkeypatch)


@pytest.mark.parametrize("name", ["which", "environ", "rmtree", "make"])
def test_not_in_api(name: str, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch):
    with pytest.raises(NameError):
        run_recipe(name, tmp_path, monkeypatch)


def test_failure_reports_the_recipe_location(tmp_path: pathlib.Path, replay):
    result = replay('# foo/package.py:12 install\nrun "false"\n', tmp_path)
    assert result.returncode == 1
    assert "foo/package.py:12 install" in result.stderr
