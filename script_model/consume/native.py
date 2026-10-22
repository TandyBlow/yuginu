"""无决斗状态的 Lua 基础函数；其余调用交还待求值边界。"""
from .helpers import HelperEntry
from .tables import ArrayIterator, TableValue
from .values import Builtin, FunctionValue, PendingValue, SymbolicConst


def call(name, args):
    if name == "type":
        v = args[0] if args else None
        if isinstance(v, PendingValue):
            return None
        if v is None:
            return ["nil"]
        if type(v) is bool:
            return ["boolean"]
        if type(v) in (int, float) or isinstance(v, SymbolicConst):
            return ["number"]
        if isinstance(v, str):
            return ["string"]
        if isinstance(v, (FunctionValue, HelperEntry, Builtin)):
            return ["function"]
        return ["table" if isinstance(v, TableValue) else "userdata"]
    if name == "table.unpack" and args and isinstance(args[0], TableValue):
        t = args[0]
        start = args[1] if len(args) > 1 else 1
        stop = args[2] if len(args) > 2 else _border(t)
        if type(start) is int and type(stop) is int:
            return [t.get(i) for i in range(start, stop + 1)]
    if name == "ipairs" and args and isinstance(args[0], TableValue):
        return [ArrayIterator(args[0])]
    return None


def _border(t):
    """Lua 序列边界：len(array) 之后补齐的稀疏位也算（t[3]=99;t[1]=1;
    t[2]=2 → 边界 3），首个缺位即停。"""
    n = len(t.array)
    while t.get(n + 1) is not None:
        n += 1
    return n
