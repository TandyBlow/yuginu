# -*- coding: utf-8 -*-
"""parse — luaparser 4.2.0 包装：解码、解析、通用遍历与名字解析。

统计口径（①清点）：
- 解码：utf-8 严格优先，失败依次 utf-8-sig/cp932/gbk/latin-1，实际编码记入 file 表
  enc 列；全部失败按解析失败入账，不静默。
- 解析：luaparser.ast.parse（ANTLR 文法，Lua 5.3）。解析失败的文件带异常摘要单独
  入账（①-3）。luaparser 维护者声明"解析成功不等价同版 luac 校验"——本工具不据此
  宣称语法无误，仅以解析成功率作为"语法读取"层指标。
"""
from luaparser import ast as last
from luaparser.astnodes import IndexNotation, Node

_ENCODINGS = ("utf-8", "utf-8-sig", "cp932", "gbk", "latin-1")


def decode_source(data):
    """bytes → (text, encoding)。全部候选编码失败时抛 UnicodeDecodeError。"""
    for enc in _ENCODINGS:
        try:
            return data.decode(enc), enc
        except (UnicodeDecodeError, LookupError):
            continue
    raise UnicodeDecodeError("utf-8", data[:32], 0, 1, "all fallback encodings failed")


def parse_source(text):
    """text → AST Chunk。失败抛异常，由调用方摘要后入账。"""
    return last.parse(text)


def iter_nodes(root):
    """先序遍历全部 AST 节点。只认 astnodes.Node，跳过 Token/注释等非节点属性。"""
    stack = [root]
    while stack:
        n = stack.pop()
        if not isinstance(n, Node):
            continue
        yield n
        children = []
        for k, v in vars(n).items():
            if k.startswith("_") or k == "comments":
                continue
            if isinstance(v, Node):
                children.append(v)
            elif isinstance(v, list):
                children.extend(x for x in v if isinstance(x, Node))
        stack.extend(reversed(children))


def _name_str(n):
    try:
        return str(n.id)
    except AttributeError:
        return None


def dotted_name(n):
    """Name / 点分 Index → 'a.b.c'；冒号索引与任意表达式 → None。

    注意 luaparser 的 Index 里 idx=字段名、value=基对象（实证：Effect.CreateEffect
    的 idx=CreateEffect、value=Effect），拼接顺序为 value.idx。
    """
    t = type(n).__name__
    if t == "Name":
        return _name_str(n)
    if t == "Index" and n.notation == IndexNotation.DOT:
        base, field = dotted_name(n.value), dotted_name(n.idx)
        if base and field:
            return base + "." + field
    return None


def invoke_parts(n):
    """方法调用 a:b(...) → (接收者名或None, 方法名)；非 Invoke 返回 None。"""
    if type(n).__name__ != "Invoke":
        return None
    src = dotted_name(n.source)
    return src, _name_str(n.func)


def node_line(n):
    """节点行号（1 基）。走 luaparser 私有 _first_token（4.2.0 实证），升级需复检。"""
    tok = getattr(n, "_first_token", None)
    line = getattr(tok, "line", None)
    return line if isinstance(line, int) and line > 0 else 0
