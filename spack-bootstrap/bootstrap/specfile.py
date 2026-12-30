# SPDX-License-Identifier: (Apache-2.0 OR MIT)
"""spec.json files with build instructions.

These are Spack's regular spec files. Three keys are added to nodes, which Spack ignores, and which
are not part of the DAG hash: ``seed``, ``instructions`` and ``sources``. The DAG hash does cover
the instructions, since the package hash is a hash of them."""

import hashlib
import json
import os
import shutil
import urllib.request
from typing import Any, Dict, List

import spack.error
import spack.spec
import spack.traverse
from spack.extensions.bootstrap import build_ir

#: The host has no influence on the bootstrap, so its operating system is not recorded
OPERATING_SYSTEM = "bootstrap"


def generate(spec: spack.spec.Spec) -> str:
    """Return the contents of a spec.json file with instructions for all nodes."""
    spec = spec.copy()
    nodes = list(spack.traverse.traverse_nodes([spec], key=id))
    targets = {str(node.target.family) for node in nodes}
    if len(targets) != 1:
        raise spack.error.SpackError(
            f"the spec has multiple targets: {', '.join(sorted(targets))}"
        )
    for node in nodes:
        node.architecture = spack.spec.ArchSpec(
            ("linux", OPERATING_SYSTEM, str(node.target.family))
        )
    _clear_hashes(nodes)

    lowered = {}
    for node in nodes:
        if getattr(node.package, "seed", False):
            continue
        try:
            lowered[node.name] = build_ir.lower(node)
        except build_ir.Unsupported as e:
            raise spack.error.SpackError(f"cannot generate instructions for {e}") from None

    for node in nodes:
        if node.name in lowered:
            node._package_hash = build_ir.instructions_hash(lowered[node.name].lines)
    _clear_hashes(nodes)

    data = spec.to_dict()
    for entry in data["spec"]["nodes"]:
        if entry["name"] not in lowered:
            entry["seed"] = True
            continue
        instructions = lowered[entry["name"]]
        entry["instructions"] = instructions.lines
        entry["sources"] = _sources(instructions, spec)
    return json.dumps(data, indent=1, ensure_ascii=True) + "\n"


def _clear_hashes(nodes: List[spack.spec.Spec]) -> None:
    for node in nodes:
        node._hash = None
        node._dunder_hash = None


def _sources(instructions: build_ir.Instructions, spec: spack.spec.Spec) -> List[Dict[str, str]]:
    result = [{"sha256": sha256, "url": url} for sha256, url in instructions.urls.items()]
    for sha256, path in sorted(instructions.files.items(), key=lambda x: x[1]):
        relative = path.replace(os.sep, "/").split("/packages/")[-1]
        result.append({"sha256": sha256, "path": f"packages/{relative}"})
    return result


def mirror(data: Dict[str, Any], repo_root: str, directory: str) -> None:
    """Put all sources in a directory, with the layout of a Spack source mirror."""
    for node in data["spec"]["nodes"]:
        for source in node.get("sources", []):
            sha256 = source["sha256"]
            ext = _extension(source["url"]) if "url" in source else ""
            dest = os.path.join(directory, "_source-cache", "archive", sha256[:2], sha256 + ext)
            if os.path.exists(dest):
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            tmp = f"{dest}.tmp"
            if "url" in source:
                print(source["url"])
                with urllib.request.urlopen(source["url"], timeout=60) as r, open(tmp, "wb") as f:
                    shutil.copyfileobj(r, f)
            else:
                shutil.copyfile(os.path.join(repo_root, source["path"]), tmp)
            with open(tmp, "rb") as f:
                actual = hashlib.sha256(f.read()).hexdigest()
            if actual != sha256:
                os.unlink(tmp)
                raise spack.error.SpackError(f"{source}: the sha256 is {actual}")
            os.rename(tmp, dest)


def _extension(url: str) -> str:
    return next((e for e in (".tar.gz", ".tar.bz2", ".tar.xz") if url.endswith(e)), "")
