# SPDX-License-Identifier: (Apache-2.0 OR MIT)
import base64
import hashlib
import io
import json
import os
import pathlib
import subprocess
import tarfile

import pytest
from conftest import ROOT, SPACK

EXTRA = ("instructions", "sources")


def b32(digest: bytes) -> str:
    return base64.b32encode(digest).decode("ascii").lower()


def dag_hash(node: dict) -> str:
    hashed = {k: v for k, v in node.items() if k != "hash" and k not in EXTRA}
    text = json.dumps(hashed, separators=(",", ":"))
    return b32(hashlib.sha1(text.encode("utf-8")).digest())


class Example:
    """A package with a tarball, a patch and a dependency, in the layout of a Spack mirror."""

    def __init__(self, root: pathlib.Path) -> None:
        self.root = root
        self.arguments: list = []
        content = io.BytesIO()
        with tarfile.open(fileobj=content, mode="w:gz") as tar:
            info = tarfile.TarInfo("example-1.0/hello")
            info.size = 6
            tar.addfile(info, io.BytesIO(b"hello\n"))
        self.archive = self.add_source(content.getvalue(), ".tar.gz")
        patch = b"--- a/hello\n+++ b/hello\n@@ -1 +1 @@\n-hello\n+world\n"
        self.patch = self.add_source(patch, "")
        self.data = self.spec()

    def add_source(self, content: bytes, extension: str) -> str:
        sha256 = hashlib.sha256(content).hexdigest()
        directory = self.root / "mirror" / "_source-cache" / "archive" / sha256[:2]
        directory.mkdir(parents=True, exist_ok=True)
        (directory / (sha256 + extension)).write_bytes(content)
        return sha256

    def node(self, name: str, instructions: list, **extra) -> dict:
        lines = "\n".join(x for x in instructions if x[0] != "#")
        node = {
            "name": name,
            "version": "1.0",
            "arch": {"platform": "linux", "platform_os": "bootstrap", "target": "aarch64"},
            "namespace": "bootstrap",
            # Text that is escaped differently by different JSON writers
            "parameters": {"x": 'é \U0001f600 / " \\ \n', "y": [], "z": {}, "b": True, "n": 1.5},
            "package_hash": b32(hashlib.sha256(lines.encode("utf-8")).digest()),
            **extra,
            "instructions": instructions,
        }
        node["hash"] = dag_hash(node)
        return node

    def spec(self) -> dict:
        path = 'env-set "PATH" "/usr/bin:/bin"'
        dep = self.node("dep", ["# dep/package.py install", 'write "${prefix}/é $$" "dep\\n"'])
        root = self.node(
            "example",
            [
                path,
                f'unpack "{self.archive}" "${{src}}"',
                'cwd "${src}"',
                f'patch "{self.patch}" "1"',
                "# example/package.py install",
                'run "cp" "hello" "${prefix}/hello"',
                'run "cp" "-r" "${dep:dep}" "${prefix}/dep"',
                'run "sh" "-c" "env > $$0" "${prefix}/env"',
            ],
            dependencies=[
                {
                    "name": "dep",
                    "hash": dep["hash"],
                    "parameters": {"deptypes": ["build"], "virtuals": []},
                }
            ],
        )
        return {"spec": {"_meta": {"version": 6}, "nodes": [root, dep]}}

    def prefix(self, i: int) -> pathlib.Path:
        node = self.data["spec"]["nodes"][i]
        return self.root / "store" / "linux-aarch64" / f"{node['name']}-1.0-{node['hash']}"

    def write_spec(self) -> pathlib.Path:
        file = self.root / "spec.json"
        file.write_text(json.dumps(self.data, indent=1), encoding="utf-8")
        return file

    def install(self, runtime: str) -> subprocess.CompletedProcess:
        file = self.write_spec()
        dirs = [x for d in ("store", "stage", "mirror") for x in (f"--{d}", str(self.root / d))]
        return subprocess.run(
            [runtime, "install", str(file), *dirs, *self.arguments],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
        )


@pytest.fixture
def example(tmp_path: pathlib.Path) -> Example:
    return Example(tmp_path)


def test_install(example: Example, runtime: str):
    result = example.install(runtime)
    assert result.returncode == 0, result.stderr
    root, dep = example.prefix(0), example.prefix(1)
    assert (root / "hello").read_text() == "world\n"
    assert (root / "dep" / "é $").read_text() == "dep\n"
    # The environment of the host does not reach the build (sh itself sets some variables)
    env = {line.split("=")[0] for line in (root / "env").read_text().splitlines()}
    assert "PATH" in env and "HOME" not in env

    # spec.json is what Spack writes: the subdag without instructions
    nodes = [
        {k: v for k, v in node.items() if k not in EXTRA} for node in example.data["spec"]["nodes"]
    ]
    for prefix, expected in ((root, nodes), (dep, nodes[1:])):
        actual = json.loads((prefix / ".spack" / "spec.json").read_text(encoding="utf-8"))
        assert actual == {"spec": {"_meta": {"version": 6}, "nodes": expected}}

    # The second time everything is installed
    before = os.stat(str(root / "hello"))
    assert example.install(runtime).returncode == 0
    assert os.stat(str(root / "hello")).st_ino == before.st_ino


def test_failed_build_is_not_installed(example: Example, runtime: str):
    root, dep = example.data["spec"]["nodes"]
    root = example.node("example", ['run "false"'], dependencies=root["dependencies"])
    example.data["spec"]["nodes"] = [root, dep]
    for _ in range(2):
        result = example.install(runtime)
        assert result.returncode == 1
        assert "example@1.0 failed to build" in result.stderr
    assert not (example.prefix(0) / ".spack" / "spec.json").exists()


def test_modified_instructions(example: Example, runtime: str):
    example.data["spec"]["nodes"][1]["instructions"][1] = 'write "${prefix}/f" "other"'
    result = example.install(runtime)
    assert result.returncode == 1
    assert "dep: the package hash does not match the instructions" in result.stderr


def test_modified_node(example: Example, runtime: str):
    example.data["spec"]["nodes"][0]["version"] = "1.1"
    result = example.install(runtime)
    assert result.returncode == 1
    assert "example: hash is" in result.stderr


def test_modified_source(example: Example, runtime: str):
    example.add_source(b"x", "")  # an unrelated file is fine
    path = next((example.root / "mirror").glob(f"**/{example.archive}.tar.gz"))
    path.write_bytes(path.read_bytes() + b"x")
    assert example.install(runtime).returncode == 1
    log = next((example.root / "stage").glob("example-*.log")).read_text(encoding="utf-8")
    assert "has sha256" in log


@pytest.mark.parametrize("target", ["aarch64", "x86_64"])
def test_specs_are_up_to_date(target: str, tmp_path: pathlib.Path):
    out = tmp_path / "spec.json"
    args = ["lower", "generate", "-o", str(out), "--target", target, "gcc"]
    subprocess.check_call([*SPACK, *args])
    committed = os.path.join(ROOT, "specs", f"gcc-{target}.json")
    with open(committed, encoding="utf-8") as f:
        assert out.read_text(encoding="utf-8") == f.read()


def test_single_package(example: Example, runtime: str):
    example.arguments = ["--package", "dep"]
    assert example.install(runtime).returncode == 0
    assert example.prefix(1).exists() and not example.prefix(0).exists()


def test_register(example: Example, runtime: str):
    """Packages that were installed in another way are not built again."""
    example.prefix(1).mkdir(parents=True)
    (example.prefix(1) / "marker").write_text("x")
    for name, mode in (("marker", 0o600), ("program", 0o700)):
        (example.prefix(1) / name).touch()
        (example.prefix(1) / name).chmod(mode)
    example.write_spec()
    prefix, stage = example.prefix(1), example.root / "stage"
    (stage / f"spack-stage-{prefix.name}" / "spack-src").mkdir(parents=True)
    (stage / "other").mkdir()
    args = [str(example.root / "spec.json"), "--store", str(example.root / "store")]
    args += ["--stage", str(stage)]
    subprocess.check_call([runtime, "register", *args, "--package", "dep"])
    assert [p.name for p in stage.iterdir()] == ["other"]
    assert (prefix / "marker").stat().st_mode & 0o7777 == 0o644
    assert (prefix / "program").stat().st_mode & 0o7777 == 0o755
    assert subprocess.run([runtime, "register", *args, "--package", "example"]).returncode == 1
    assert example.install(runtime).returncode == 0
    assert (example.prefix(1) / "marker").exists()
