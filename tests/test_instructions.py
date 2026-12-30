# SPDX-License-Identifier: (Apache-2.0 OR MIT)
import os
import pathlib
import subprocess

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
    tracer = ir.Tracer("linux")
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
    tracer = ir.Tracer("linux")
    tracer.filter_file(regex, repl, "runtime")
    result = replay("\n".join(tracer.lines), tmp_path)
    assert result.returncode == 0, result.stderr
    assert runtime.read_text(encoding="utf-8") == python.read_text(encoding="utf-8")


@pytest.mark.parametrize("regex", ["a|ab", "a*?", "(?i)a", r"a\b", "(ab)*", "a$b", "(?=a)"])
def test_regex_without_posix_equivalent(regex: str):
    with pytest.raises(ir.Unsupported):
        ir.posix_regex(regex)


def test_file_system_access_is_rejected():
    original = os.stat
    tracer = ir.Tracer("linux")
    with tracer.activate():
        for query in (os.path.exists, os.listdir, open):
            with pytest.raises(ir.Unsupported):
                query("Makefile")  # type: ignore[operator]
        os.symlink("a", "b")
    assert tracer.lines[-1] == 'symlink "a" "b"'
    assert os.stat is original


def test_failure_reports_the_recipe_location(tmp_path: pathlib.Path, replay):
    result = replay('# foo/package.py:12 install\nrun "false"\n', tmp_path)
    assert result.returncode == 1
    assert "foo/package.py:12 install" in result.stderr
