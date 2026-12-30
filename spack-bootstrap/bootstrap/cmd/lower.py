# SPDX-License-Identifier: (Apache-2.0 OR MIT)
import json
import os
import sys

import spack.concretize
import spack.config
import spack.repo
import spack.spec
import spack.store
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
    seeds = sp.add_parser("seeds", help="prepare a checkout of shpack to build the seeds")
    seeds.add_argument("file")
    seeds.add_argument("shpack", help="checkout of shpack, in which files are modified")
    register = sp.add_parser("register-seeds", help="add the seeds in the store to the database")
    register.add_argument("file")


def lower(parser, args):
    if args.lower_command == "generate":
        with spack.config.CONFIG.override("packages:all:require", [f"target={args.target}"]):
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
        specfile.mirror(data, spack.repo.PATH.get_repo("bootstrap").root, args.directory)
    elif args.lower_command == "seeds":
        spec = spack.spec.Spec.from_specfile(args.file)
        tree = os.path.abspath(args.shpack)
        distfiles = os.path.join(tree, "distfiles")
        specfile.write_seed_scripts(spec, tree, spack.store.STORE.root, distfiles)
    elif args.lower_command == "register-seeds":
        for node in spack.spec.Spec.from_specfile(args.file).traverse(order="post"):
            if getattr(node.package, "seed", None):
                if not os.path.isdir(node.prefix):
                    raise SystemExit(f"error: {node.prefix} does not exist")
                spack.store.STORE.layout.create_install_directory(node)
                spack.store.STORE.db.add(node, explicit=False)
