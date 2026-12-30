# SPDX-License-Identifier: (Apache-2.0 OR MIT)
import json
import os
import pathlib
import re
import subprocess

from conftest import ROOT, SPACK_ROOT


def test_seed_scripts_use_default_prefixes(tmp_path: pathlib.Path):
    """The kaem scripts must install to where bootstrap-spack and Spack look for the seeds."""
    bootstrap = tmp_path / "shpack" / "bootstrap"
    bootstrap.mkdir(parents=True)
    (bootstrap / "start.kaem").write_text("A=1\nSEED=${STORE}/tcc-0.9.27\nB=${SEED}/bin\n")
    specfile = os.path.join(ROOT, "specs", "gcc-aarch64.json")
    subprocess.check_call(
        [
            os.path.join(ROOT, "bin", "spack"),
            "-c",
            f"config:install_tree:root:{tmp_path}/store",
            "lower",
            "seeds",
            specfile,
            str(tmp_path),
        ],
        env=dict(os.environ, SPACK=os.path.join(SPACK_ROOT, "bin", "spack")),
    )
    with open(specfile, encoding="utf-8") as f:
        nodes = json.load(f)["spec"]["nodes"]
    expected = {
        n["name"]: f"${{STORE}}/linux-aarch64/{n['name']}-{n['version']}-{n['hash']}"
        for n in nodes
        if "seed" in n
    }
    start = (bootstrap / "start.kaem").read_text()
    assert start == f"A=1\nSEED={expected.pop('tcc')}\nB=${{SEED}}/bin\n"
    base = (bootstrap / "base.kaem").read_text()
    assert sorted(re.findall("PREFIX=(.*)", base)) == sorted(expected.values())
    assert f"STORE={tmp_path}/store\n" in (tmp_path / "shpack.conf").read_text()
