"""What the Python sources UCG ships name, read from their syntax trees, for the tests that scan them.

A text a source names is often built: from two pieces, in an f-string, by
`join`, as `Path / part`, or from a constant another module holds. `Sources`
puts such a text together again, as far as the syntax alone tells it, so a scan
finds a file's name however it is written.

- `Sources(scripts)` reads every Python file under a scripts folder but its
  tests: the top-level scripts, `lib/` and the hooks.
- `Sources.texts(node, place)` is each text the expression `node` can be at the
  place `place`, `UNKNOWN` standing in it for what the syntax does not tell: a
  parameter, or what a call gives.
- `Sources.expressions()` gives each expression with the place it stands in, a
  docstring left out. A place is a file, the outermost function, class or
  module-level name it lies in, and the scopes its names are looked up in.

It follows a name through a module-level constant, an import of one, an
assignment of the same function, a loop and a comprehension over texts. It does
not follow a value through a call of another function, an attribute of an
object or a file. A name bound several times can be each of what it is bound to.

Stdlib only.
"""

from __future__ import annotations

import ast
import itertools
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

UNKNOWN = "\0"
# An expression that could be more texts than this is told as unknown.
_MOST = 64
_THE_MODULE = "the module"
_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


class Place(NamedTuple):
    """Where an expression stands: its file, the outermost thing that holds it, and the functions around it, the
    innermost last."""

    file: str
    name: str
    functions: tuple[ast.AST, ...]


def _bound(target: ast.AST, value: ast.AST, element: bool) -> Iterator[tuple[str, ast.AST, bool]]:
    """Each name `target` binds to `value`, or, with `element`, to each element of `value`."""
    if isinstance(target, ast.Name):
        yield target.id, value, element
    elif isinstance(target, (ast.Tuple, ast.List)) and isinstance(value, (ast.Tuple, ast.List)) and not element:
        if len(target.elts) == len(value.elts):
            for one, its in zip(target.elts, value.elts):
                yield from _bound(one, its, False)


def _bindings(nodes) -> dict[str, list[tuple[ast.AST, bool]]]:
    """What each name is bound to by the statements and expressions `nodes`."""
    bound: dict[str, list[tuple[ast.AST, bool]]] = {}
    for node in nodes:
        found: list = []
        if isinstance(node, ast.Assign):
            found = [pair for target in node.targets for pair in _bound(target, node.value, False)]
        elif isinstance(node, (ast.AnnAssign, ast.NamedExpr)) and node.value is not None:
            found = list(_bound(node.target, node.value, False))
        elif isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)):
            found = list(_bound(node.target, node.iter, True))
        for name, value, element in found:
            bound.setdefault(name, []).append((value, element))
    return bound


def _product(parts: list[set[str]]) -> set[str]:
    """Every text made of one text of each of `parts`, in order."""
    count = 1
    for part in parts:
        count *= len(part)
    return {"".join(chosen) for chosen in itertools.product(*parts)} if count <= _MOST else {UNKNOWN}


class Sources:
    """The Python files under `scripts`, its tests aside, by their path from there."""

    def __init__(self, scripts: Path):
        files = [path for path in sorted(scripts.rglob("*.py")) if path.relative_to(scripts).parts[0] != "tests"]
        self.trees = {path.relative_to(scripts).as_posix(): ast.parse(path.read_text(encoding="utf-8")) for path in files}
        self._modules = {file.removesuffix(".py").replace("/", "."): file for file in self.trees}
        self._constants = {file: _bindings(tree.body) for file, tree in self.trees.items()}
        self._imports = {file: self._imported(tree) for file, tree in self.trees.items()}
        self._locals: dict[int, dict] = {}

    def _imported(self, tree: ast.Module) -> dict[str, tuple[str, str | None]]:
        """Each name an import of a kernel module binds in `tree`: the module's file, and the name taken from it, None
        for the module itself."""
        found: dict[str, tuple[str, str | None]] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name in self._modules:
                        found[alias.asname or alias.name] = (self._modules[alias.name], None)
            elif isinstance(node, ast.ImportFrom) and not node.level:
                for alias in node.names:
                    whole = f"{node.module}.{alias.name}"
                    if whole in self._modules:
                        found[alias.asname or alias.name] = (self._modules[whole], None)
                    elif node.module in self._modules:
                        found[alias.asname or alias.name] = (self._modules[node.module], alias.name)
        return found

    def expressions(self) -> Iterator[tuple[ast.expr, Place]]:
        """Every expression of the sources and its place."""
        for file, tree in self.trees.items():
            for node in tree.body:
                name = getattr(node, "name", None)
                if name is None and isinstance(node, (ast.Assign, ast.AnnAssign)):
                    targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                    name = next((target.id for target in targets if isinstance(target, ast.Name)), None)
                yield from self._under(node, Place(file, name or _THE_MODULE, ()))

    def _under(self, node: ast.AST, place: Place) -> Iterator[tuple[ast.expr, Place]]:
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            return  # a docstring
        if isinstance(node, ast.expr):
            yield node, place
        inside = place._replace(functions=(*place.functions, node)) if isinstance(node, (*_FUNCTIONS, ast.Lambda)) else place
        for child in ast.iter_child_nodes(node):
            yield from self._under(child, inside)

    def _held(self, name: str, place: Place) -> list[tuple[ast.AST, bool, Place]]:
        """What the name `name` is bound to at `place`, each with the place its own names are looked up in; empty for a
        name of the language, a parameter and what no assignment tells."""
        for depth in range(len(place.functions), 0, -1):
            function = place.functions[depth - 1]
            if id(function) not in self._locals:
                self._locals[id(function)] = _bindings(ast.walk(function))
            bound = self._locals[id(function)].get(name)
            if bound:
                return [(value, element, place) for value, element in bound]
        top = Place(place.file, _THE_MODULE, ())
        if name in self._constants[place.file]:
            return [(value, element, top) for value, element in self._constants[place.file][name]]
        file, taken = self._imports[place.file].get(name, (None, None))
        return [] if file is None or taken is None else self._constant(file, taken)

    def _constant(self, file: str, name: str) -> list[tuple[ast.AST, bool, Place]]:
        top = Place(file, _THE_MODULE, ())
        return [(value, element, top) for value, element in self._constants[file].get(name, [])]

    def _named(self, node: ast.AST, place: Place) -> list[tuple[ast.AST, bool, Place]]:
        """What the name or the attribute `node` is bound to."""
        if isinstance(node, ast.Name):
            return self._held(node.id, place)
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            file, taken = self._imports[place.file].get(node.value.id, (None, None))
            if file is not None and taken is None:
                return self._constant(file, node.attr)
        return []

    def elements(self, node: ast.AST, place: Place, seen: frozenset = frozenset()) -> list[tuple[ast.AST, Place]] | None:
        """The elements of the tuple, the list, the set or the keys of the dict `node` is; None where it is none the
        syntax tells."""
        if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
            return [(element, place) for element in node.elts]
        if isinstance(node, ast.Dict):
            return [(key, place) for key in node.keys if key is not None]
        if isinstance(node, (ast.Name, ast.Attribute)) and id(node) not in seen:
            for value, element, where in self._named(node, place):
                found = None if element else self.elements(value, where, seen | {id(node)})
                if found is not None:
                    return found
        return None

    def texts(self, node: ast.AST | None, place: Place, seen: frozenset = frozenset()) -> set[str]:
        """Each text `node` can be, put together from its parts, UNKNOWN in the place of a part the syntax does not tell."""
        if node is None or id(node) in seen:
            return {UNKNOWN}
        seen = seen | {id(node)}

        def of(part: ast.AST) -> set[str]:
            return self.texts(part, place, seen)

        if isinstance(node, ast.Constant):
            return {node.value} if isinstance(node.value, str) else {UNKNOWN}
        if isinstance(node, ast.JoinedStr):
            return _product([of(part.value if isinstance(part, ast.FormattedValue) else part) for part in node.values])
        if isinstance(node, ast.BinOp):
            if isinstance(node.op, ast.Add):
                return _product([of(node.left), of(node.right)])
            if isinstance(node.op, ast.Div):
                return _product([of(node.left), {"/"}, of(node.right)])
            if isinstance(node.op, ast.Mod):
                given = node.right.elts if isinstance(node.right, ast.Tuple) else [node.right]
                return self._filled(of(node.left), "%s", [of(part) for part in given])
            return {UNKNOWN}
        if isinstance(node, (ast.IfExp, ast.BoolOp)):
            parts = [node.body, node.orelse] if isinstance(node, ast.IfExp) else node.values
            return set().union(*(of(part) for part in parts))
        if isinstance(node, ast.NamedExpr):
            return of(node.value)
        if isinstance(node, (ast.Name, ast.Attribute)):
            found: set[str] = set()
            for value, element, where in self._named(node, place):
                if not element:
                    found |= self.texts(value, where, seen)
                    continue
                for one, its in self.elements(value, where) or [(None, where)]:
                    found |= self.texts(one, its, seen)
            return found if 0 < len(found) <= _MOST else {UNKNOWN}
        return self._called(node, of, place) if isinstance(node, ast.Call) else {UNKNOWN}

    def _called(self, node: ast.Call, of, place: Place) -> set[str]:
        """The texts of a call that puts texts together: `join`, `format`, `Path`, `str` and the like."""
        name = getattr(node.func, "attr", getattr(node.func, "id", ""))
        arguments = [argument for argument in node.args if not isinstance(argument, ast.Starred)]
        owner = node.func.value if isinstance(node.func, ast.Attribute) else None
        if name == "join" and owner is not None and len(arguments) == 1:
            pieces = self.elements(arguments[0], place)
            if pieces is None:
                return {UNKNOWN}
            separators, parts = of(owner), [self.texts(piece, where) for piece, where in pieces]
            return set().union(*(_product([part for held in parts for part in ({separator}, held)][1:]) for separator in separators))
        if name == "format" and owner is not None:
            return self._filled(of(owner), "{}", [of(argument) for argument in arguments])
        if name in ("join", "joinpath", "Path", "PurePath", "PosixPath") and arguments:
            parts = [of(argument) for argument in arguments]
            if name == "joinpath":
                parts.insert(0, of(owner))
            return _product([part for held in parts for part in ({"/"}, held)][1:])
        if name == "with_name" and arguments:
            return _product([{f"{UNKNOWN}/"}, of(arguments[0])])
        if name == "with_suffix" and arguments:
            return _product([{text.rpartition(".")[0] or text for text in of(owner)}, of(arguments[0])])
        if name in ("str", "fspath", "expanduser", "resolve", "lower", "strip") and (arguments or owner is not None):
            return of(arguments[0] if arguments else owner)
        return {UNKNOWN}

    @staticmethod
    def _filled(texts: set[str], hole: str, given: list[set[str]]) -> set[str]:
        """`texts`, each hole filled with what is given for it."""
        for held in given:
            texts = {text.replace(hole, one, 1) for text in texts for one in held}
            if len(texts) > _MOST:
                return {UNKNOWN}
        return texts
