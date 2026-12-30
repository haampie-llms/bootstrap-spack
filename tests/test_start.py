# SPDX-License-Identifier: (Apache-2.0 OR MIT)
import os
import pathlib
import re
import subprocess
from typing import List

import pytest
from conftest import ROOT, SPACK
from spack.extensions.bootstrap import specfile

import spack.error


@pytest.mark.parametrize("target", ["aarch64", "x86_64"])
def test_start_script_is_up_to_date(target: str, tmp_path: pathlib.Path):
    out = tmp_path / f"start-{target}.kaem"
    spec = os.path.join(ROOT, "specs", f"gcc-{target}.json")
    subprocess.check_call([*SPACK, "lower", "start", spec, "-o", str(out)])
    for name in (out.name, f"start-{target}.sha256"):
        with open(os.path.join(ROOT, "specs", name), encoding="utf-8") as f:
            assert (tmp_path / name).read_text(encoding="utf-8") == f.read()


@pytest.mark.parametrize(
    "line,expected",
    [
        ("# tcc/package.py install", ["# tcc/package.py install"]),
        ('env-set "A" "${dep:some-dep}/bin b"', ['A="${dep_some_dep}/bin b"']),
        ('run "${dep:x}/bin/y" "-o" "${prefix}/z"', ["${dep_x}/bin/y -o ${prefix}/z"]),
        ('cwd "${src}/a"', ["cd ${src}/a"]),
        ('mkdirp "a" "b"', ["${bin}/mkdir -p a", "${bin}/mkdir -p b"]),
        ('install "${file:abc}" "f"', ["${bin}/cp ${archive}/ab/abc.gz f", "${bin}/chmod 644 f"]),
        (
            'install "f" "${prefix}/bin/f"',
            ["${bin}/cp f ${prefix}/bin/f", "${bin}/chmod 755 ${prefix}/bin/f"],
        ),
    ],
)
def test_kaem_commands(line: str, expected: List[str]):
    assert specfile._kaem_commands(line, {"abc": "ab/abc.gz"}) == expected


@pytest.mark.parametrize(
    "line",
    [
        'filter "a" "b" "c"',
        r'run "echo" "a\nb"',
        'run "echo" "a b"',
        'run "echo" ""',
        'run "echo" "$$HOME"',
    ],
)
def test_no_equivalent_in_kaem(line: str):
    with pytest.raises(spack.error.SpackError):
        specfile._kaem_commands(line, {})


def test_checksums_of_start_script():
    """All archives that the script reads are verified, and exist in the mirror by that name."""
    for target in ("aarch64", "x86_64"):
        name = os.path.join(ROOT, "specs", f"start-{target}")
        with open(f"{name}.kaem", encoding="utf-8") as f:
            script = f.read()
        with open(f"{name}.sha256", encoding="utf-8") as f:
            checksums = dict(reversed(line.split()) for line in f)
        used = set(re.findall(r"\$\{archive\}/(\S+)", script))
        assert used and used == set(checksums)
        assert all(os.path.basename(k).startswith(v) for k, v in checksums.items())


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
