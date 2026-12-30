# SPDX-License-Identifier: (Apache-2.0 OR MIT)
import hashlib
import os
import pathlib
import re
import subprocess

import pytest
from conftest import ROOT, SPACK_ROOT
from spack.extensions.bootstrap import specfile

import spack.error


@pytest.mark.parametrize("target", ["aarch64", "x86_64"])
def test_start_script_is_up_to_date(target: str, tmp_path: pathlib.Path):
    out = tmp_path / f"start-{target}.sh"
    spec = os.path.join(ROOT, "specs", f"gcc-{target}.json")
    env = dict(os.environ, SPACK=os.path.join(SPACK_ROOT, "bin", "spack"))
    subprocess.check_call(
        [os.path.join(ROOT, "bin", "spack"), "lower", "start", spec, "-o", str(out)], env=env
    )
    with open(os.path.join(ROOT, "specs", out.name), encoding="utf-8") as f:
        assert out.read_text(encoding="utf-8") == f.read()


def test_shell_quoting(tmp_path: pathlib.Path):
    """Arguments are the same in the shell as in the runtime."""
    line = r'run "printf" "%s|" "a b" "$$HOME \"q\" \\" "${dep:some-dep}/x" "${prefix}"'
    command = specfile._shell_command(line, {})
    script = f"dep_some_dep=/dep; prefix='/p q'; {command}"
    out = subprocess.check_output(["sh", "-c", script], universal_newlines=True)
    assert out == 'a b|$HOME "q" \\|/dep/x|/p q|'


@pytest.mark.parametrize("line", ['filter "a" "b" "c"', r'run "echo" "a\nb"', 'run "echo" "`x`"'])
def test_no_equivalent_in_shell(line: str):
    with pytest.raises(spack.error.SpackError):
        specfile._shell_command(line, {})


def script(tmp_path: pathlib.Path, *instructions: str) -> pathlib.Path:
    """A start script that installs a fake tcc with the given instructions."""
    content = b"data\n"
    sha256 = hashlib.sha256(content).hexdigest()
    archive = tmp_path / "mirror" / "_source-cache" / "archive" / sha256[:2]
    archive.mkdir(parents=True)
    (archive / sha256).write_bytes(content)
    node = {
        "name": "tcc",
        "version": "1",
        "hash": "h",
        "arch": {"platform": "linux", "target": "aarch64"},
        "sources": [{"sha256": sha256, "path": "packages/tcc/data"}],
        "instructions": [x.replace("FILE", f"${{file:{sha256}}}") for x in instructions],
    }
    text = specfile.start_script({"spec": {"nodes": [node]}}, "specs/x.json", "start.sh")
    # Stop before the part that needs a real tcc
    text = text[: text.index('\n"$dep_tcc/bin/tcc"')]
    file = tmp_path / "specs" / "start.sh"
    file.parent.mkdir()
    file.write_text(text, encoding="utf-8")
    return file


def run(file: pathlib.Path) -> subprocess.CompletedProcess:
    dirs = [str(file.parent.parent / d) for d in ("store", "stage", "mirror")]
    return subprocess.run(
        ["sh", str(file), *dirs],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
    )


def test_start_script(tmp_path: pathlib.Path):
    file = script(
        tmp_path,
        "# tcc/package.py install",
        'env-set "PATH" "/nonexistent"',
        'mkdirp "${prefix}/bin" "${src}"',
        'install "FILE" "${prefix}/bin/data"',
        'cwd "${src}"',
        'check-file "${prefix}/bin/data"',
    )
    result = run(file)
    assert result.returncode == 0, result.stdout + result.stderr
    assert (tmp_path / "store/linux-aarch64/tcc-1-h/bin/data").read_text() == "data\n"


def test_start_script_stops_at_first_error(tmp_path: pathlib.Path):
    file = script(tmp_path, 'mkdirp "${src}"', 'run "false"', 'mkdirp "${prefix}/later"')
    assert run(file).returncode == 1
    assert not (tmp_path / "store/linux-aarch64/tcc-1-h/later").exists()


def test_start_script_checks_sources(tmp_path: pathlib.Path):
    file = script(tmp_path, 'mkdirp "${prefix}/bin"')
    data = next(p for p in (tmp_path / "mirror").glob("**/*") if p.is_file())
    data.write_bytes(b"other\n")
    assert run(file).returncode != 0
    assert not (tmp_path / "store/linux-aarch64/tcc-1-h").exists()


def test_patch_program(tmp_path: pathlib.Path):
    """The patch program of the tcc package, which is normally compiled by tcc_cc."""
    directory = os.path.join(ROOT, "spack_repo", "bootstrap", "packages", "tcc", "files")
    with open(os.path.join(directory, "patch.c"), encoding="utf-8") as f:
        source = "#include <fcntl.h>\n#include <unistd.h>\n" + f.read()
    (tmp_path / "patch.c").write_text(source, encoding="utf-8")
    exe = str(tmp_path / "patch")
    subprocess.check_call(["cc", "-o", exe, str(tmp_path / "patch.c")])
    old = "".join(f"{i}\n" for i in range(1, 21))
    new = re.sub(r"^3\n", "", old.replace("\n10\n", "\n10\nten\n"), flags=re.M) + "end"
    tree = tmp_path / "tree"
    for name, text in (("a/f", old), ("b/f", new + "\n"), ("b/new", "x\n")):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text(text)
    tree.mkdir()
    (tree / "f").write_text(old)
    diff = subprocess.run(
        ["diff", "-u", "a/f", "b/f"], cwd=str(tmp_path), stdout=subprocess.PIPE
    ).stdout
    diff = b"Description\n\n" + diff + b"--- /dev/null\n+++ b/new\n@@ -0,0 +1 @@\n+x\n"
    (tmp_path / "x.patch").write_bytes(diff)
    subprocess.check_call([exe, "../x.patch"], cwd=str(tree))
    assert (tree / "f").read_text() == new + "\n"
    assert (tree / "new").read_text() == "x\n"
    # Lines that do not match are an error
    assert subprocess.run([exe, "../x.patch"], cwd=str(tree)).returncode == 1
