# SPDX-License-Identifier: (Apache-2.0 OR MIT)
import json
import os
import sys
from unittest import mock

import spack.concretize
import spack.config
import spack.platforms
import spack.repo
from spack.extensions.bootstrap import specfile

description = "generate spec.json files with build instructions"
section = "build"
level = "long"


def setup_parser(subparser):
    sp = subparser.add_subparsers(metavar="SUBCOMMAND", dest="lower_command", required=True)
    generate = sp.add_parser("generate", help="write a spec.json file with instructions")
    generate.add_argument("spec")
    generate.add_argument(
        "--target", choices=("aarch64", "x86_64"), required=True, help="target of all packages"
    )
    generate.add_argument("-o", "--output", help="default is standard output")
    mirror = sp.add_parser("mirror", help="download the sources that a spec.json file needs")
    mirror.add_argument("file")
    mirror.add_argument("directory")
    mirror.add_argument("--package", help="only for this package and its dependencies")
    start = sp.add_parser(
        "start",
        help="write a kaem script that installs everything, starting without a compiler or shell",
    )
    start.add_argument("file")
    start.add_argument("-o", "--output", required=True)


def lower(parser, args):
    if args.lower_command == "generate":
        # On Linux, the libc of the host would be a candidate for our own glibc package
        no_host_libc = mock.patch("spack.platforms.using_libc_compatibility", lambda: False)
        require_target = spack.config.CONFIG.override(
            "packages:all:require", [f"target={args.target}"]
        )
        with no_host_libc, require_target:
            spec = spack.concretize.concretize_one(f"{args.spec} target={args.target}")
        text = specfile.generate(spec)
        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(text)
        else:
            sys.stdout.write(text)
    elif args.lower_command == "mirror":
        with open(args.file, encoding="utf-8") as f:
            data = json.load(f)
        nodes = specfile.closure(data, args.package or data["spec"]["nodes"][0]["name"])
        specfile.mirror(nodes, spack.repo.PATH.get_repo("bootstrap").root, args.directory)
    elif args.lower_command == "start":
        with open(args.file, encoding="utf-8") as f:
            data = json.load(f)
        root = os.path.dirname(os.path.dirname(os.path.abspath(args.file)))
        spec = os.path.relpath(os.path.abspath(args.file), root)
        name = os.path.splitext(args.output)[0]
        texts = specfile.start_script(data, spec, f"specs/{os.path.basename(name)}.sha256")
        for path, text in zip((args.output, f"{name}.sha256"), texts):
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
