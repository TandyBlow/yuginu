"""Lua 标量运算：不把 bool 当 number；未知值不填 nil/false。"""
import operator

from .values import PendingValue, SymbolicConst


OPS = {"+": operator.add, "-": operator.sub, "*": operator.mul,
       "/": operator.truediv, "//": operator.floordiv, "%": operator.mod,
       "^": operator.pow, "&": operator.and_, "|": operator.or_,
       "~": operator.xor, "<<": operator.lshift, ">>": operator.rshift,
       "<": operator.lt, "<=": operator.le, ">": operator.gt,
       ">=": operator.ge}


def number(v):
    return v.value if isinstance(v, SymbolicConst) else v


def truth(v):
    if isinstance(v, PendingValue):
        return None
    return v is not None and v is not False


def binary(op, a, b, x, site):
    from .serialize import plain
    def pending():
        return PendingValue(x, site, f"binop:{op}",
                            context={"lhs": plain(a), "rhs": plain(b)})
    if isinstance(a, PendingValue) or isinstance(b, PendingValue):
        return pending()
    if op in ("==", "~="):
        if isinstance(a, SymbolicConst) or isinstance(b, SymbolicConst):
            if a is None or b is None:
                equal = False
            elif number(a) is None or number(b) is None:
                return pending()
            else:
                equal = number(a) == number(b)
        elif isinstance(a, bool) != isinstance(b, bool):
            equal = False
        else:
            equal = a == b
        return equal if op == "==" else not equal
    a, b = number(a), number(b)
    try:
        if op == ".." and type(a) in (int, float, str) and type(b) in (int, float, str):
            return str(a) + str(b)
        if type(a) in (int, float) and type(b) in (int, float):
            return OPS[op](a, b)
    except (ArithmeticError, ValueError, TypeError, KeyError):
        pass
    return pending()
