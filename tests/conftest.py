# SPDX-License-Identifier: (Apache-2.0 OR MIT)
"""Run with an interpreter that has pytest: SPACK_ROOT=~/spack python3 -m pytest tests"""

import os
import shutil
import subprocess
import sys
import types

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPACK_ROOT = os.environ.get("SPACK_ROOT", os.path.expanduser("~/spack"))
SPACK = (os.path.join(SPACK_ROOT, "bin", "spack"), "-C", os.path.join(ROOT, "config"))

sys.path.insert(0, os.path.join(SPACK_ROOT, "lib", "spack"))


# Spack imports extensions by the path in config.yaml, which tests do not read
_extension = types.ModuleType("spack.extensions.bootstrap")
_extension.__path__ = [os.path.join(ROOT, "spack-bootstrap", "bootstrap")]
sys.modules["spack.extensions.bootstrap"] = _extension


@pytest.fixture(scope="session")
def runtime(tmp_path_factory: pytest.TempPathFactory) -> str:
    cc = shutil.which("cc")
    if cc is None:
        pytest.skip("needs a C compiler")
    exe = str(tmp_path_factory.mktemp("runtime") / "bootstrap-spack")
    subprocess.check_call(
        [cc, "-std=c99", "-o", exe, os.path.join(ROOT, "runtime", "bootstrap-spack.c")]
    )
    return exe
