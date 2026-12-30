# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)
"""Evaluate the build procedure of a concrete spec into a list of instructions.

Recipes are loaded a second time, with an implementation of ``spack.package`` that has the same
directives and types, but functions that record an instruction instead of performing it. It is
deliberately small: recipes that use anything else, or import other modules, are rejected.

Branches on the spec are evaluated by Python and leave no trace. Things that are unknown before the
build (prefixes, the source directory, the number of jobs) are variables.

``runtime/bootstrap-spack.c`` executes the result.
"""

import base64
import builtins
import contextlib
import functools
import hashlib
import importlib.util
import os
import re
import sys
import tempfile
import types
from typing import Any, Callable, Dict, Iterator, List, NamedTuple, Optional, Tuple

import spack.build_environment
import spack.builder
import spack.multimethod
import spack.package
import spack.package_base
import spack.patch
import spack.repo
import spack.spec
import spack.util.environment as environment
import spack.util.prefix

if sys.version_info >= (3, 11):
    from re import _constants as sre_constants  # type: ignore[attr-defined]
    from re import _parser as sre_parse  # type: ignore[attr-defined]
else:
    import sre_constants
    import sre_parse


def _text(value: Any) -> str:
    """Exactly a string, with the names of variables."""
    return str.__str__(value) if isinstance(value, str) else str(value)


#: Variables are embedded in strings as an absolute path, so that os.path functions work on them.
_MARK = "/@spack-ir@"
_VARIABLE = re.compile(re.escape(_MARK) + r"/([A-Za-z0-9_.:-]+)@")


class Unsupported(BaseException):
    """The recipe does something that cannot be lowered. Not an ``Exception``, because recipes
    may catch those."""


def variable(name: str) -> str:
    return f"{_MARK}/{name}@"


def _escape(text: str) -> str:
    for char, escaped in (("\\", "\\\\"), ('"', '\\"'), ("\n", "\\n"), ("\t", "\\t")):
        text = text.replace(char, escaped)
    return text.replace("\r", "\\r").replace("$", "$$")


def quote(value: Any) -> str:
    parts = _VARIABLE.split(_text(value))
    # Even entries are literal text, odd ones variable names
    if any("@spack-ir@" in text for text in parts[::2]):
        raise Unsupported("path computation above a variable directory")
    if any("\0" in text for text in parts[::2]):
        raise Unsupported("NUL byte in string")
    return '"%s"' % "".join(
        "${%s}" % part if i % 2 else _escape(part) for i, part in enumerate(parts)
    )


_CLASSES = {
    sre_constants.CATEGORY_DIGIT: "0-9",
    sre_constants.CATEGORY_SPACE: "[:space:]",
    sre_constants.CATEGORY_WORD: "[:alnum:]_",
}


def posix_regex(pattern: str) -> str:
    """Translate a Python regex to a POSIX extended regex. Only accepts the subset for which both
    find the same match. For instance, alternatives are rejected, since Python takes the first and
    POSIX the longest."""
    if _MARK in pattern:
        raise Unsupported("regex contains a variable")

    def char(code: int) -> str:
        if code > 127 or code in (0, 10):
            raise Unsupported(f"regex: character {code}")
        return chr(code)

    def literal(code: int) -> str:
        c = char(code)
        return "\\" + c if c in r"\.[]{}()*+?^$|" else c

    def bracket(items) -> str:
        negate, body, special = "", "", set()
        for op, arg in items:
            if op is sre_constants.NEGATE:
                negate = "^"
            elif op is sre_constants.LITERAL and chr(arg) in "]^[-":
                special.add(chr(arg))
            elif op is sre_constants.LITERAL:
                body += "\n" if arg == 10 else char(arg)
            elif op is sre_constants.RANGE:
                body += f"{char(arg[0])}-{char(arg[1])}"
            elif op is sre_constants.CATEGORY and arg in _CLASSES:
                body += _CLASSES[arg]
            else:
                raise Unsupported(f"regex: {op} in brackets")
        if special == {"^"} and not body and not negate:
            return "\\^"
        # There is no escaping in brackets, these characters are literal by position
        first = "]" if "]" in special else ""
        last = "".join(c for c in "[^-" if c in special)
        if last.startswith("^") and not (negate or first or body):
            last = "-^"  # what remains is [\^-]
        return f"[{negate}{first}{body}{last}]"

    def convert(items) -> str:
        out = ""
        for i, (op, arg) in enumerate(items):
            if op is sre_constants.LITERAL:
                out += literal(arg)
            elif op is sre_constants.NOT_LITERAL:
                out += bracket([(sre_constants.NEGATE, None), (sre_constants.LITERAL, arg)])
            elif op is sre_constants.ANY:
                out += "[^\n]"
            elif op is sre_constants.IN:
                out += bracket(arg)
            elif op is sre_constants.AT and arg is sre_constants.AT_BEGINNING:
                out += "^"
            elif op is sre_constants.AT and arg is sre_constants.AT_END:
                if items is not parsed.data or i != len(items) - 1:
                    raise Unsupported("regex: $ in the middle")
                out += "(\n?)$"  # see the runtime
            elif op is sre_constants.SUBPATTERN and arg[0] and not arg[1] and not arg[2]:
                out += f"({convert(arg[3])})"
            elif op is sre_constants.MAX_REPEAT:
                low, high, sub = arg
                if len(sub) != 1 or sub[0][0] in (sre_constants.SUBPATTERN, sre_constants.AT):
                    raise Unsupported("regex: repeated group")
                counts = {(0, 1): "?", (0, sre_constants.MAXREPEAT): "*"}
                counts[(1, sre_constants.MAXREPEAT)] = "+"
                upper = "" if high is sre_constants.MAXREPEAT else high
                out += convert(sub) + counts.get((low, high), f"{{{low},{upper}}}")
            else:
                raise Unsupported(f"regex: {op}")
        return out

    parsed = sre_parse.parse(pattern)
    if parsed.state.flags & ~re.UNICODE:
        raise Unsupported("regex: flags")
    if parsed.state.groups > 10:
        raise Unsupported("regex: more than 9 groups")
    return convert(parsed.data)


class SymbolicPath(spack.util.prefix.Prefix):
    """A path that is unknown until the build. Recipes can only extend it, or embed it in another
    string: whatever inspects it would silently see the name of the variable."""

    def __getattr__(self, name: str) -> "SymbolicPath":
        if name.startswith("__"):
            raise AttributeError(name)
        return SymbolicPath(os.path.join(self, name))

    def join(self, string: str) -> "SymbolicPath":  # type: ignore[override]
        return SymbolicPath(os.path.join(self, string))

    # os.path.join uses these two
    def startswith(self, prefix, *args) -> bool:
        return True if prefix == os.sep else self._inspect()

    def endswith(self, suffix, *args) -> bool:
        return False if suffix == os.sep else self._inspect()

    def _inspect(self, *args, **kwargs):
        raise Unsupported("the value of a path is unknown until the build")

    __contains__ = __getitem__ = __iter__ = _inspect  # type: ignore[assignment]
    __lt__ = __le__ = __gt__ = __ge__ = _inspect  # type: ignore[assignment]
    split = rsplit = splitlines = partition = rpartition = _inspect  # type: ignore[assignment]
    replace = strip = lstrip = rstrip = _inspect  # type: ignore[assignment]
    find = rfind = index = rindex = count = _inspect  # type: ignore[assignment]


class _Executable:
    """Records commands. Does not have an output, since there is none yet."""

    def __init__(self, tracer: "Tracer", name: str) -> None:
        self._tracer = tracer
        self._name = name

    def __call__(self, *args: Any, **kwargs: Any) -> None:
        if kwargs:
            raise Unsupported(f"Executable argument: {', '.join(sorted(kwargs))}")
        self._tracer.emit("run", self._name, *args)


class _MakeExecutable(_Executable):
    def __init__(self, tracer: "Tracer", name: str, *, jobs: int) -> None:
        super().__init__(tracer, name)
        self._jobs = jobs

    def __call__(self, *args: Any, parallel: bool = True, **kwargs: Any) -> None:
        parallel = parallel and self._jobs != 1
        super().__call__(f"-j{variable('jobs')}" if parallel else "-j1", *args, **kwargs)


class Tracer:
    def __init__(self, package_dir: Optional[str] = None) -> None:
        self.package_dir = package_dir
        #: Files of the package that the instructions refer to, by sha256
        self.files: Dict[str, str] = {}
        self.lines: List[str] = []
        self.location = ""
        self.cwd = variable("src")

    def emit(self, op: str, *args: Any) -> None:
        location = self._location()
        if location != self.location:
            self.location = location
            self.lines.append(f"# {location}")
        self.lines.append(" ".join([op] + [quote(self._package_file(arg)) for arg in args]))

    def _package_file(self, arg: Any) -> Any:
        """Refer to files that are distributed with the recipe by their content."""
        if not self.package_dir or self.package_dir not in _text(arg):
            return arg
        path = _text(arg)
        if not path.startswith(self.package_dir + os.sep) or not os.path.isfile(path):
            raise Unsupported(f"not a file of the package: {path}")
        return variable(f"file:{self.add_file(path)}")

    def add_file(self, path: str) -> str:
        with open(path, "rb") as f:
            sha256 = hashlib.sha256(f.read()).hexdigest()
        self.files[sha256] = path
        return sha256

    def _location(self) -> str:
        frame = sys._getframe(1)
        while frame is not None:
            if frame.f_globals.get("__name__", "").startswith("spack_repo."):
                path = frame.f_code.co_filename.replace(os.sep, "/")
                short = "/".join(path.split("/")[-2:])
                # No line number: it depends on the version of Python for multiline statements
                return f"{short} {frame.f_code.co_name}"
            frame = frame.f_back  # type: ignore[assignment]
        return "spack"

    @contextlib.contextmanager
    def working_dir(self, dirname, *, create: bool = False):
        previous = self.cwd
        if create:
            self.emit("mkdirp", dirname)
        self.chdir(dirname)
        yield
        self.chdir(previous)

    def chdir(self, path) -> None:
        path = os.path.normpath(os.path.join(self.cwd, _text(path)))
        if path != self.cwd:
            self.emit("cwd", path)
            self.cwd = path

    def mkdirp(self, *paths, mode=None, group=None, default_perms=None) -> None:
        if mode is not None or group is not None or default_perms is not None:
            raise Unsupported("mkdirp with permissions")
        self.emit("mkdirp", *paths)

    def install_tree(self, src, dest) -> None:
        if re.search(r"[*?\[]", _text(src)):
            raise Unsupported("install_tree with a glob")
        self.emit("install-tree", src, dest)

    def install(self, src, dest) -> None:
        if re.search(r"[*?\[]", _text(src)):
            raise Unsupported("install with a glob")
        self.emit("install", src, dest)

    def filter_file(self, regex: str, repl: str, *filenames: str, string: bool = False) -> None:
        if callable(repl):
            raise Unsupported("filter_file with a function")
        if not filenames:
            return
        # What filter_file does to backslashes, such that only \1 .. \9 and \\ are special
        parts = re.split(r"(\\[1-9])", _text(repl).replace(r"\\", "\\"))
        repl = "".join(p if i % 2 else p.replace("\\", r"\\") for i, p in enumerate(parts))
        if string:
            if not regex or "\n" in regex:
                raise Unsupported("filter_file: empty or multiline string")
            self.emit("replace", regex, repl, *filenames)
        else:
            self.emit("filter", posix_regex(regex), repl, *filenames)

    def package_api(self) -> types.ModuleType:
        """The ``spack.package`` that recipes import."""
        module = types.ModuleType("spack.package")
        for name in _DECLARATIVE:
            setattr(module, name, getattr(spack.package, name))
        recorded = {
            "Executable": functools.partial(_Executable, self),
            "MakeExecutable": functools.partial(_MakeExecutable, self),
            "filter_file": self.filter_file,
            "force_remove": lambda *paths: self.emit("remove-f", *paths),
            "install": self.install,
            "install_tree": self.install_tree,
            "mkdirp": lambda *paths: self.emit("mkdirp", *paths),
            "symlink": lambda src, dest: self.emit("symlink", src, dest),
            "working_dir": self.working_dir,
        }
        for name, function in recorded.items():
            setattr(module, name, function)
        setattr(module, "__all__", [*_DECLARATIVE, *recorded])
        return module


#: What recipes can use of spack.package, other than what is recorded
_DECLARATIVE = (
    "EnvironmentModifications",
    "InstallError",
    "Package",
    "Prefix",
    "Spec",
    "conflicts",
    "depends_on",
    "join_path",
    "license",
    "patch",
    "resource",
    "run_after",
    "run_before",
    "variant",
    "version",
    "when",
)

#: Give access to the host, or have a different result every time
_NO_BUILTINS = ("breakpoint", "compile", "eval", "exec", "hash", "id", "input", "open", "print")


class Recipes:
    """Loads recipes that see the given ``spack.package``, and nothing else."""

    def __init__(self, package_api: types.ModuleType) -> None:
        self.package_api = package_api
        self.modules: Dict[str, types.ModuleType] = {}
        self.builtins = dict(vars(builtins))
        for name in _NO_BUILTINS:
            self.builtins[name] = self._rejected(name)
        self.builtins["__import__"] = self._import

    def _rejected(self, name: str) -> Callable:
        def rejected(*args, **kwargs):
            raise Unsupported(f"{name}() in a recipe")

        return rejected

    def _import(self, name, globals=None, locals=None, fromlist=(), level=0):
        if level == 0 and fromlist:
            if name == "spack.package":
                return self.package_api
            if name.startswith("spack_repo."):
                return self.load(name)
        raise Unsupported(f"import of {name}: recipes can only import spack.package")

    def load(self, name: str) -> types.ModuleType:
        if name in self.modules:
            return self.modules[name]
        found = importlib.util.find_spec(name)
        if found is None or found.origin is None:
            raise Unsupported(f"no module {name}")
        module = types.ModuleType(name)
        module.__file__ = found.origin
        setattr(module, "__builtins__", self.builtins)
        self.modules[name] = module
        # Spack looks up the module of a package class
        previous = sys.modules.get(name)
        sys.modules[name] = module
        with open(found.origin, encoding="utf-8") as f:
            code = compile(f.read(), found.origin, "exec")
        try:
            exec(code, vars(module))
        finally:
            if previous is not None:
                sys.modules[name] = previous
            else:
                del sys.modules[name]
        return module

    @contextlib.contextmanager
    def activate(self) -> Iterator[None]:
        """Replace the modules that Spack imported."""
        previous = {name: sys.modules.get(name) for name in self.modules}
        sys.modules.update(self.modules)
        try:
            yield
        finally:
            for name, module in previous.items():
                if module is not None:
                    sys.modules[name] = module
                else:
                    del sys.modules[name]


class _Stage:
    """Stands in for a stage that does not exist yet."""

    path = SymbolicPath(variable("stage"))
    source_path = SymbolicPath(variable("src"))

    def __getattr__(self, name: str):
        raise Unsupported(f"stage.{name}")


class _SetupContext(spack.build_environment.SetupContext):
    """Only the hooks of packages: the search paths that Spack adds depend on what is installed."""

    def __init__(self, spec: spack.spec.Spec) -> None:
        super().__init__(spec, context=spack.build_environment.Context.BUILD)

    def _make_buildtime_detectable(self, dep, env) -> None:
        pass

    def _prepend_bin_dirs(self, dep, env) -> None:
        pass


def _emit_environment(tracer: Tracer, env: environment.EnvironmentModifications) -> None:
    for mod in env.env_modifications:
        if type(mod) is environment.SetEnv:
            tracer.emit("env-set", mod.name, mod.value)
        elif type(mod) is environment.UnsetEnv:
            tracer.emit("env-unset", mod.name)
        elif type(mod) is environment.PrependPath:
            tracer.emit("env-prepend", mod.name, mod.value, mod.separator)
        elif type(mod) is environment.AppendPath:
            tracer.emit("env-append", mod.name, mod.value, mod.separator)
        elif type(mod) is environment.AppendFlagsEnv:
            tracer.emit("env-append", mod.name, mod.value, mod.separator)
        else:
            raise Unsupported(f"environment modification {type(mod).__name__}")


@contextlib.contextmanager
def _empty_directory():
    """Run in an empty directory, and verify that no operation was performed for real."""
    previous = os.getcwd()
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        try:
            yield
            leaked = os.listdir(tmp)
        finally:
            os.chdir(previous)
        if leaked:
            raise Unsupported(f"not recorded, but executed: {', '.join(sorted(leaked))}")


class Instructions(NamedTuple):
    lines: List[str]
    #: Archives to download: sha256 to url
    urls: Dict[str, str]
    #: Files that are distributed with the recipe: sha256 to path
    files: Dict[str, str]


def lower(spec: spack.spec.Spec) -> Instructions:
    """Return the build instructions of a concrete spec, which start in an empty environment."""
    if not spec.concrete:
        raise ValueError("can only lower concrete specs")
    spec = spec.copy()

    nodes = list(spec.traverse(root=False))
    if len({node.name for node in nodes}) != len(nodes):
        raise Unsupported("multiple dependencies with the same name")
    spec._prefix = SymbolicPath(variable("prefix"))
    for node in nodes:
        node._prefix = SymbolicPath(variable(f"dep:{node.name}"))

    tracer = Tracer()
    urls: Dict[str, str] = {}
    recipes = Recipes(tracer.package_api())
    try:
        classes = []
        for node in (spec, *nodes):
            original = spack.repo.PATH.get_pkg_class(node.fullname)
            classes.append(getattr(recipes.load(original.__module__), original.__name__))
        with recipes.activate(), _empty_directory():
            for node, cls in zip((spec, *nodes), classes):
                node._package = cls(node)
                if cls.setup_dependent_package is not _NO_DEPENDENT_SETUP:
                    raise Unsupported(f"{node.name}: setup_dependent_package")
            pkg = spec.package
            pkg.stage = _Stage()  # type: ignore[assignment]
            tracer.package_dir = pkg.package_dir
            for module in recipes.modules.values():
                # The real number is a variable; what matters is whether the build is parallel
                setattr(module, "make_jobs", 2 if pkg.parallel else 1)
            _lower(tracer, pkg, spack.builder.create(pkg), urls)
    except Unsupported as e:
        raise Unsupported(f"{spec.name}: {_error_location(e) or 'spack'}: {e}") from None
    except (AttributeError, NameError) as e:
        location = _error_location(e)
        if location is None:
            raise
        raise Unsupported(f"{spec.name}: {location}: {e}") from None
    return Instructions(tracer.lines, urls, tracer.files)


_NO_DEPENDENT_SETUP = spack.package_base.PackageBase.setup_dependent_package


def _error_location(error: BaseException) -> Optional[str]:
    """Innermost recipe frame of an error."""
    location, tb = None, error.__traceback__
    while tb is not None:
        if tb.tb_frame.f_globals.get("__name__", "").startswith("spack_repo."):
            path = tb.tb_frame.f_code.co_filename.replace(os.sep, "/")
            location = "/".join(path.split("/")[-2:]) + f":{tb.tb_lineno}"
        tb = tb.tb_next
    return location


def _lower(
    tracer: Tracer,
    pkg: spack.package_base.PackageBase,
    builder: spack.builder.Builder,
    urls: Dict[str, str],
) -> None:
    spec = pkg.spec
    _emit_environment(tracer, _SetupContext(spec).get_env_modifications())

    version = pkg.versions[spec.version]
    if not pkg.has_code:
        tracer.emit("mkdirp", variable("src"))
    elif "sha256" in version:
        url = pkg.url_for_version(spec.version)
        urls[version["sha256"]] = url
        if version.get("expand", True):
            tracer.emit("unpack", version["sha256"], variable("src"))
        else:
            tracer.emit("mkdirp", variable("src"))
            tracer.emit("install", *_archive(version["sha256"], url))
    else:
        raise Unsupported(f"no sha256 for version {spec.version}")
    for resource in _resources(pkg):
        sha256 = getattr(resource.fetcher, "digest", None)
        if not sha256 or len(sha256) != 64:
            raise Unsupported("resource without sha256")
        if resource.destination:
            raise Unsupported("resource with a destination")
        urls[sha256] = resource.fetcher.url
        if not resource.fetcher.expand_archive:
            tracer.emit("install", *_archive(sha256, resource.fetcher.url))
            continue
        if not isinstance(resource.placement, str):
            raise Unsupported("resource without placement")
        tracer.emit("unpack", sha256, os.path.join(variable("src"), resource.placement))
    tracer.lines.append(f"cwd {quote(tracer.cwd)}")

    for patch in spec.patches:
        if not isinstance(patch, spack.patch.FilePatch) or patch.working_dir != ".":
            raise Unsupported("patch: only files in the repository, applied to the source dir")
        if patch.reverse:
            raise Unsupported("patch: reverse")
        tracer.add_file(patch.path)
        tracer.emit("patch", patch.sha256, patch.level)
    if callable(getattr(pkg, "patch", None)):
        try:
            pkg.patch()  # type: ignore[attr-defined]
        except spack.multimethod.NoSuchMethodError:
            pass

    def check_prefix(_) -> None:
        for op, paths in (
            ("check-file", pkg.sanity_check_is_file),
            ("check-dir", pkg.sanity_check_is_dir),
        ):
            for path in [paths] if isinstance(paths, str) else paths:
                tracer.emit(op, os.path.join(pkg.prefix, path))
        tracer.emit("check-not-empty", pkg.prefix)

    for phase in builder:
        phase.run_after = [
            check_prefix if fn is spack.builder.sanity_check_prefix else fn
            for fn in phase.run_after
        ]
        phase.execute()


def _archive(sha256: str, url: str) -> Tuple[str, str]:
    """Where an archive is, and where recipes expect it if it is not expanded."""
    return variable(f"file:{sha256}"), os.path.join(variable("src"), url.split("/")[-1])


def _resources(pkg: spack.package_base.PackageBase) -> List[Any]:
    return [
        resource
        for when, resources in pkg.resources.items()
        if pkg.spec.satisfies(when)
        for resource in resources
    ]


def instructions_hash(lines: List[str]) -> str:
    """Hash of the instructions without source locations, in the format of a package hash. It
    includes the checksums of all sources, but not their URLs."""
    text = "\n".join(line for line in lines if not line.startswith("#"))
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    return base64.b32encode(digest).decode("ascii").lower()
