"""Decide whether the code of `python3 -c "<code>"` can only read and print.
Every kind of statement, name, attribute and import must be on a list here; anything else makes the answer False.
`open` may only be called directly, for reading, so it can never be passed on or renamed."""
from __future__ import annotations

import ast

IMPORTS = {"json", "sys", "re", "os", "glob", "pathlib", "collections", "csv", "datetime"}
FROM = {"pathlib": {"Path"}, "collections": {"Counter", "defaultdict"}, "glob": {"glob"}}
BUILTINS = {"print", "len", "sorted", "set", "list", "dict", "tuple", "str", "int", "float", "bool", "sum", "min", "max", "any",
            "all", "enumerate", "zip", "range", "map", "filter", "reversed", "repr", "round", "isinstance", "next", "iter", "abs"}
# One list for all objects, so a name that is harmless on one and writes on another (str.replace, os.replace) must stay out.
ATTRS = set("""load loads dumps argv stdin stdout exit path environ listdir walk getcwd sep
strip lstrip rstrip split rsplit splitlines partition rpartition startswith endswith lower upper title join count find index
isdigit zfill ljust rjust encode decode get items keys values append extend sort add update union most_common
read readline readlines read_text read_bytes exists is_file is_dir iterdir glob rglob name stem suffix parent parts
relative_to resolve as_posix stat st_size st_mtime basename dirname isfile isdir getsize splitext
findall finditer search match fullmatch sub compile group groups start end I M S
Counter defaultdict Path reader DictReader date today isoformat""".split())
NODES = (ast.Module, ast.Expr, ast.Assign, ast.AugAssign, ast.For, ast.While, ast.If, ast.With, ast.withitem, ast.comprehension,
         ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp, ast.Call, ast.Name, ast.Attribute, ast.Subscript, ast.Slice,
         ast.Constant, ast.JoinedStr, ast.FormattedValue, ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare, ast.IfExp, ast.Tuple,
         ast.List, ast.Dict, ast.Set, ast.Starred, ast.Lambda, ast.arguments, ast.arg, ast.keyword, ast.Import, ast.ImportFrom,
         ast.alias, ast.Pass, ast.Continue, ast.Break, ast.Assert, ast.operator, ast.unaryop, ast.boolop, ast.cmpop,
         ast.expr_context)
READ_MODES = {"r", "rb", "rt"}


def _opens_for_reading(call: ast.Call) -> bool:
    modes = call.args[1:] + [k.value for k in call.keywords if k.arg == "mode"]
    return (1 <= len(call.args) <= 2 and not isinstance(call.args[0], ast.Starred)
            and all(k.arg in ("mode", "encoding", "errors") for k in call.keywords)
            and all(isinstance(m, ast.Constant) and m.value in READ_MODES for m in modes))


def only_reads(code: str) -> bool:
    if len(code) > 20000:
        return False
    try:
        tree = ast.parse(code)
        nodes = list(ast.walk(tree))
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return False
    if not all(isinstance(n, NODES) for n in nodes):
        return False
    imported: set[str] = set()
    top = True                                        # imports come first, before the code could change where they load from
    for stmt in tree.body:
        if isinstance(stmt, (ast.Import, ast.ImportFrom)):
            if not top or any(a.asname for a in stmt.names):
                return False
            names = {a.name for a in stmt.names}
            allowed = IMPORTS if isinstance(stmt, ast.Import) else FROM.get(stmt.module or "", set()) if not stmt.level else set()
            if not names <= allowed:
                return False
            imported |= names
        else:
            top = False
    if sum(isinstance(n, (ast.Import, ast.ImportFrom)) for n in nodes) != sum(
            isinstance(n, (ast.Import, ast.ImportFrom)) for n in tree.body):
        return False
    bound = {n.id for n in nodes if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load)}
    bound |= {n.arg for n in nodes if isinstance(n, ast.arg)}
    if bound & (BUILTINS | imported | {"open"}):
        return False
    opened = set()
    for n in nodes:
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "open":
            if not _opens_for_reading(n):
                return False
            opened.add(id(n.func))
    for n in nodes:
        if isinstance(n, ast.Attribute) and (n.attr not in ATTRS or not isinstance(n.ctx, ast.Load)):
            return False
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and id(n) not in opened and n.id not in (
                BUILTINS | imported | bound):
            return False
    return True
