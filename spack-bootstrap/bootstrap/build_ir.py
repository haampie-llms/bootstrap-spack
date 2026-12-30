# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)
"""Evaluate the build procedure of a concrete spec into a list of instructions.

The phases of a package are executed with the build related part of the package API replaced by
functions that record an operation instead of performing it. Branches on the spec are evaluated by
Python and leave no trace. Things that are unknown before the build (prefixes, the source
directory, the number of jobs, search results) are variables. A recipe that depends on the state
of the file system or on the output of a command raises :class:`Unsupported`.

``runtime/bootstrap-spack.c`` executes the result.
"""

import base64
import builtins
import contextlib
import hashlib
import os
import pathlib
import re
import stat
import subprocess
import sys
import tempfile
from typing import Any, Callable, Dict, List, NamedTuple, Optional, Tuple

import spack.build_environment
import spack.builder
import spack.multimethod
import spack.package_base
import spack.patch
import spack.spec
import spack.util.environment as environment
import spack.util.executable
import spack.util.filesystem as fs

if sys.version_info >= (3, 11):
    from re import _constants as sre_constants  # type: ignore[attr-defined]
    from re import _parser as sre_parse  # type: ignore[attr-defined]
else:
    import sre_constants
    import sre_parse

# The originals, because Tracer.activate replaces them
_open = open
_stat = os.stat


def _isfile(path: str) -> bool:
    try:
        return stat.S_ISREG(_stat(path).st_mode)
    except OSError:
        return False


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
    parts = _VARIABLE.split(str(value))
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


class SymbolicLibraries:
    """Result of a library search that happens during the build."""

    def __init__(self, tracer: "Tracer", name: str) -> None:
        self._tracer = tracer
        self._name = name

    @property
    def directories(self) -> "SymbolicLibraries.Directories":
        return SymbolicLibraries.Directories(self._tracer, self._name)

    def __getattr__(self, name: str):
        raise Unsupported(f"LibraryList.{name}")

    def _state(self, *args):
        raise Unsupported("control flow depends on a library search")

    __bool__ = __len__ = __iter__ = __getitem__ = __add__ = __radd__ = _state

    def __str__(self) -> str:
        raise Unsupported("str(LibraryList)")

    class Directories:
        def __init__(self, tracer: "Tracer", name: str) -> None:
            self._tracer = tracer
            self._name = name

        def __getitem__(self, index) -> str:
            if index != 0:
                raise Unsupported("LibraryList.directories, other than the first")
            name = self._tracer.new_variable()
            self._tracer.emit("dirname", name, variable(self._name))
            return variable(name)

        def _state(self, *args):
            raise Unsupported("control flow depends on a library search")

        __bool__ = __len__ = __iter__ = _state


class _TracedFile:
    """File opened for writing."""

    def __init__(self, tracer: "Tracer", path: str, op: str) -> None:
        self.tracer, self.path, self.op = tracer, path, op
        self.content: List[str] = []
        self.closed = False

    def write(self, text: str) -> int:
        if not isinstance(text, str):
            raise Unsupported("writing bytes")
        self.content.append(text)
        return len(text)

    def writelines(self, lines) -> None:
        for line in lines:
            self.write(line)

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            self.tracer.emit(self.op, self.path, "".join(self.content))

    def __enter__(self) -> "_TracedFile":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if exc_type is None:
            self.close()

    def __getattr__(self, name: str):
        raise Unsupported(f"file.{name}")


#: Modules between a recipe and the operating system
_HELPERS = ("os", "posixpath", "genericpath", "glob", "shutil", "pathlib", "contextlib")


class Tracer:
    def __init__(self, platform: str, package_dir: Optional[str] = None) -> None:
        self.platform = platform
        self.package_dir = package_dir
        #: Files of the package that the instructions refer to, by sha256
        self.files: Dict[str, str] = {}
        self.lines: List[str] = []
        self.location = ""
        self.cwd = variable("src")
        self.count = 0

    def new_variable(self) -> str:
        self.count += 1
        return f"v{self.count}"

    def emit(self, op: str, *args: Any) -> None:
        location = self._location()
        if location != self.location:
            self.location = location
            self.lines.append(f"# {location}")
        self.lines.append(" ".join([op] + [quote(self._package_file(arg)) for arg in args]))

    def _package_file(self, arg: Any) -> Any:
        """Refer to files that are distributed with the recipe by their content."""
        if not self.package_dir or self.package_dir not in str(arg):
            return arg
        path = str(arg)
        if not path.startswith(self.package_dir + os.sep) or not _isfile(path):
            raise Unsupported(f"not a file of the package: {path}")
        return variable(f"file:{self.add_file(path)}")

    def add_file(self, path: str) -> str:
        with _open(path, "rb") as f:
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

    def _is_traced(self, path: Any) -> bool:
        """Whether an OS call is on behalf of the recipe, instead of Spack itself."""
        if isinstance(path, int):
            return False
        path = os.fspath(path)
        if isinstance(path, bytes):
            path = os.fsdecode(path)
        if _MARK in path or not os.path.isabs(path):
            return True
        frame = sys._getframe(2)
        while frame is not None:
            name = frame.f_globals.get("__name__", "")
            if name not in _HELPERS and name not in (__name__, fs.__name__):
                return name.startswith("spack_repo.")
            frame = frame.f_back  # type: ignore[assignment]
        return False

    # Replacements for the package API

    def run(self, exe, *args, **kwargs) -> None:
        kwargs.pop("ignore_quotes", None)
        given = sorted(k for k, v in kwargs.items() if v is not None)
        if given:
            raise Unsupported(f"Executable argument: {', '.join(given)}")
        if exe._default_env or len(exe._default_envmod):
            raise Unsupported("Executable with its own environment")
        self.emit("run", *exe.exe, *args)

    def make(self, exe, *args, parallel: bool = True, **kwargs) -> None:
        parallel = parallel and exe.jobs != 1
        self.run(exe, f"-j{variable('jobs')}" if parallel else "-j1", *args, **kwargs)

    @contextlib.contextmanager
    def working_dir(self, dirname, *, create: bool = False):
        previous = self.cwd
        if create:
            self.emit("mkdirp", dirname)
        self.chdir(dirname)
        yield
        self.chdir(previous)

    def chdir(self, path) -> None:
        path = os.path.normpath(os.path.join(self.cwd, str(path)))
        if path != self.cwd:
            self.emit("cwd", path)
            self.cwd = path

    def mkdirp(self, *paths, mode=None, group=None, default_perms=None) -> None:
        if mode is not None or group is not None or default_perms is not None:
            raise Unsupported("mkdirp with permissions")
        self.emit("mkdirp", *paths)

    def install_tree(self, src, dest, symlinks: bool = True, ignore=None) -> None:
        if not symlinks or ignore or re.search(r"[*?\[]", str(src)):
            raise Unsupported("install_tree with a glob, ignore= or symlinks=")
        self.emit("install-tree", src, dest)

    def filter_file(
        self,
        regex,
        repl,
        *filenames,
        string: bool = False,
        backup: bool = False,
        ignore_absent: bool = False,
        start_at=None,
        stop_at=None,
        encoding=None,
    ) -> None:
        if callable(repl):
            raise Unsupported("filter_file with a function")
        if backup or ignore_absent or start_at or stop_at:
            raise Unsupported("filter_file: backup, ignore_absent, start_at or stop_at")
        if not filenames:
            return
        # What filter_file does to backslashes, such that only \1 .. \9 and \\ are special
        parts = re.split(r"(\\[1-9])", repl.replace(r"\\", "\\"))
        repl = "".join(p if i % 2 else p.replace("\\", r"\\") for i, p in enumerate(parts))
        if string:
            if not regex or "\n" in regex:
                raise Unsupported("filter_file: empty or multiline string")
            self.emit("replace", regex, repl, *filenames)
        else:
            self.emit("filter", posix_regex(regex), repl, *filenames)

    def find_libraries(
        self, libraries, root, shared=True, recursive=False, runtime=True, max_depth=None
    ) -> SymbolicLibraries:
        if not recursive or max_depth is not None or self.platform == "windows":
            raise Unsupported("find_libraries: only recursive searches on Unix")
        names = [libraries] if isinstance(libraries, str) else libraries
        suffixes = ["a"] if not shared else ["so"]
        if shared and self.platform == "darwin":
            suffixes.append("dylib")
        result = self.new_variable()
        self.emit("find-libs", result, root, *(f"{n}.{s}" for n in names for s in suffixes))
        return SymbolicLibraries(self, result)

    def which(self, *args, path=None, required: bool = False):
        if not required or path is not None or len(args) != 1:
            raise Unsupported("which: only which(name, required=True)")
        return spack.util.executable.Executable(args[0])

    def _record(self, op: str) -> Callable:
        def record(*args) -> None:
            if args:
                self.emit(op, *args)

        return record

    # Replacements for operating system functions

    def _os_record(self, op: str, original: Callable) -> Callable:
        def record(*args, **kwargs):
            if not self._is_traced(args[-1]):
                return original(*args, **kwargs)
            if kwargs:
                raise Unsupported(f"os.{original.__name__} with {', '.join(kwargs)}")
            self.emit(op, *args)

        return record

    def _os_query(self, name: str, original: Callable) -> Callable:
        def query(*args, **kwargs):
            if self._is_traced(args[0] if args else "."):
                raise Unsupported(f"{name}: depends on the file system during the build")
            return original(*args, **kwargs)

        return query

    def _open(self, original: Callable) -> Callable:
        def traced_open(file, mode="r", *args, **kwargs):
            if not self._is_traced(file):
                return original(file, mode, *args, **kwargs)
            if mode not in ("w", "a"):
                raise Unsupported(f"open: mode {mode}")
            return _TracedFile(self, file, {"w": "write", "a": "append"}[mode])

        return traced_open

    @contextlib.contextmanager
    def activate(self):
        """Replace the package API, wherever it has been star-imported already."""
        replacements: List[Tuple[Any, Callable]] = [
            (fs.working_dir, self.working_dir),
            (fs.mkdirp, self.mkdirp),
            (fs.install, lambda src, dest: self.emit("install", src, dest)),
            (fs.install_tree, self.install_tree),
            (fs.filter_file, self.filter_file),
            (fs.force_remove, self._record("remove-f")),
            (fs.touch, self._record("touch")),
            (fs.set_executable, self._record("set-executable")),
            (fs.find_libraries, self.find_libraries),
            (spack.util.executable.which, self.which),
        ]
        by_id = {id(original): new for original, new in replacements}
        os_functions: Dict[str, Callable] = {}
        undo: List[Tuple[Any, str, Any]] = []

        def patch(owner: Any, name: str, value: Any) -> None:
            undo.append((owner, name, getattr(owner, name)))
            setattr(owner, name, value)

        executable = spack.util.executable.Executable
        try:
            for name, op in (
                ("mkdir", "mkdirp"),
                ("makedirs", "mkdirp"),
                ("symlink", "symlink"),
                ("rename", "rename"),
                ("remove", "remove"),
                ("unlink", "remove"),
            ):
                os_functions[name] = self._os_record(op, getattr(os, name))
            for name in ("stat", "lstat", "listdir", "scandir", "readlink", "chmod", "access"):
                os_functions[name] = self._os_query(f"os.{name}", getattr(os, name))
            # Recipes may hold a reference to the original, like symlink from spack.package
            by_id.update((id(getattr(os, name)), new) for name, new in os_functions.items())
            for name, module in list(sys.modules.items()):
                if name == fs.__name__ or name.startswith("spack_repo."):
                    for key, value in list(vars(module).items()):
                        if id(value) in by_id:
                            patch(module, key, by_id[id(value)])
            # Python 3.9 and older: pathlib has references to os functions too
            accessor = getattr(pathlib, "_NormalAccessor", None)
            for key, value in list(vars(accessor).items()) if accessor else ():
                if id(value) in by_id:
                    patch(accessor, key, staticmethod(by_id[id(value)]))
            patch(executable, "__call__", lambda exe, *a, **kw: self.run(exe, *a, **kw))
            patch(
                spack.build_environment.MakeExecutable,
                "__call__",
                lambda exe, *a, **kw: self.make(exe, *a, **kw),
            )

            def no_popen(*args, **kwargs):
                raise Unsupported("subprocess")

            patch(subprocess, "Popen", no_popen)
            for name, new in os_functions.items():
                patch(os, name, new)
            patch(os, "getcwd", lambda: self.cwd)
            patch(os, "chdir", self.chdir)
            patch(builtins, "open", self._open(builtins.open))
            yield
        finally:
            for owner, name, value in reversed(undo):
                setattr(owner, name, value)


class _Stage:
    """Stands in for a stage that does not exist yet."""

    path = variable("stage")
    source_path = variable("src")

    def __getattr__(self, name: str):
        raise Unsupported(f"stage.{name}")


class _Sys:
    """The sys module as seen by a recipe, with the platform of the spec instead of the host."""

    def __init__(self, platform: str) -> None:
        self.platform = {"windows": "win32"}.get(platform, platform)

    def __getattr__(self, name: str):
        return getattr(sys, name)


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

    spec.set_prefix(variable("prefix"))
    nodes = list(spec.traverse(root=False))
    if len({node.name for node in nodes}) != len(nodes):
        raise Unsupported("multiple dependencies with the same name")
    for node in nodes:
        node.set_prefix(variable(f"dep:{node.name}"))

    # Import all recipes before replacing the package API
    pkg = spec.package
    for node in nodes:
        spack.builder.create(node.package)
    pkg.stage = _Stage()  # type: ignore[assignment]
    builder = spack.builder.create(pkg)

    tracer = Tracer(str(spec.architecture.platform), pkg.package_dir)
    urls: Dict[str, str] = {}
    fake_sys = _Sys(tracer.platform)
    modules = [m for n, m in sys.modules.items() if n.startswith("spack_repo.")]
    modules = [m for m in modules if getattr(m, "sys", None) is sys]
    try:
        for module in modules:
            module.sys = fake_sys  # type: ignore[attr-defined]
        with _empty_directory(), tracer.activate():
            _lower(tracer, pkg, builder, urls)
    except Unsupported as e:
        raise Unsupported(f"{spec.name}: {_error_location(e) or 'spack'}: {e}") from None
    finally:
        for module in modules:
            module.sys = sys  # type: ignore[attr-defined]
    return Instructions(tracer.lines, urls, tracer.files)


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
    context = _SetupContext(spec)
    context.set_all_package_py_globals()

    module = spack.build_environment.ModuleChangePropagator(pkg)
    # The real number is a variable; what matters here is whether the build is parallel
    module.make_jobs = 2 if pkg.parallel else 1
    module.dso_suffix = {"darwin": "dylib", "windows": "dll"}.get(tracer.platform, "so")
    module.propagate_changes_to_mro()

    _emit_environment(tracer, context.get_env_modifications())

    if pkg.resources and any(spec.satisfies(when) for when in pkg.resources):
        raise Unsupported("resource")
    version = pkg.versions[spec.version]
    if "sha256" not in version:
        raise Unsupported(f"no sha256 for version {spec.version}")
    urls[version["sha256"]] = pkg.url_for_version(spec.version)
    tracer.emit("unpack", version["sha256"], variable("src"))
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


def instructions_hash(lines: List[str]) -> str:
    """Hash of the instructions without source locations, in the format of a package hash. It
    includes the checksums of all sources, but not their URLs."""
    text = "\n".join(line for line in lines if not line.startswith("#"))
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    return base64.b32encode(digest).decode("ascii").lower()
