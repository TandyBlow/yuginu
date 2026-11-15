# -*- coding: utf-8 -*-
"""closure_fidelity — Lua 侧整脚本结构扫描（词法 + 顶层 + 函数体）。

顶层不再按名称抽子串：整份源码先词法化，再沿顶层切出**语句**，只允许
`function <name>(...) ... end` 定义（其余顶层构造一律拒收，含擦除型赋值与
条件包裹）。每个函数的定义上下文（顶层、唯一）由该切分确定，函数体用语句
层解析器还原为结构清单，保留块归属/实参分组/运算符/括号/绑定/返回值个数。
子集外语法抛错→调用方拒收（不静默通过）。
"""
import zipfile

from .closure_fidelity_statements import Parser
from .closure_fidelity_tokens import CLOSER, OPENER, tokenize  # noqa: F401

ZIP = 'D:/software/MDPro3/Data/script.zip'


def _header_name(toks, i):
    """`function` 之后必须是 `name(.name)*(`；返回 (name, body_start)。"""
    j = i + 1
    if j >= len(toks) or toks[j][0] != 'name':
        raise ValueError('anonymous or expression function at top level')
    name = toks[j][1]
    j += 1
    while j < len(toks) and toks[j] == ('op', '.'):
        if j + 1 >= len(toks) or toks[j + 1][0] != 'name':
            raise ValueError('malformed function name')
        name += '.' + toks[j + 1][1]
        j += 2
    if j >= len(toks) or toks[j] != ('op', '('):
        raise ValueError('function header without parameter list')
    return name, j


def top_definitions(toks):
    """沿顶层切出语句；只接受 function 定义。返回 [(name, tokens)]。"""
    out, i = [], 0
    while toks[i][0] != 'eof':
        if toks[i] == ('op', ';'):
            i += 1
            continue
        if toks[i] != ('kw', 'function'):
            raise ValueError(f'top-level statement outside subset: '
                             f'{toks[i]!r}')
        name, _ = _header_name(toks, i)
        depth, j = 0, i
        while j < len(toks):
            kind, value = toks[j]
            if kind == 'kw' and value in OPENER:
                depth += 1
            elif kind == 'kw' and value in CLOSER:
                depth -= 1
                if depth == 0:
                    break
            j += 1
        if depth != 0:
            raise ValueError('unterminated block at top level')
        out.append((name, toks[i:j + 1]))
        i = j + 1
    return out


def _depth0_definitions(toks):
    """宽松模式：只在块深度 0 采集 function 定义，其余顶层构造不纳入。"""
    out, depth, i = [], 0, 0
    while toks[i][0] != 'eof':
        kind, value = toks[i]
        if depth == 0 and kind == 'kw' and value == 'function':
            try:
                name, _ = _header_name(toks, i)
            except ValueError:  # 顶层匿名函数表达式：其内部不是顶层定义
                depth += 1
                i += 1
                continue
            j = i
            while j < len(toks):
                k2, v2 = toks[j]
                if k2 == 'kw' and v2 in OPENER:
                    depth += 1
                elif k2 == 'kw' and v2 in CLOSER:
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            if depth != 0:
                raise ValueError('unterminated block at top level')
            out.append((name, toks[i:j + 1]))
            i = j + 1
            continue
        if kind == 'kw' and value in OPENER:
            depth += 1
        elif kind == 'kw' and value in CLOSER:
            depth -= 1
        i += 1
    return out


def script_layout(src, strict=True):
    """整份源码 → 顶层函数名序列与定义片段。

    strict=True（根卡脚本）：顶层只允许 function 定义，其余顶层构造拒收。
    strict=False（库文件）：只采集块深度 0 的函数定义（整库保真不在本轮）。
    """
    toks = tokenize(src)
    defs = top_definitions(toks) if strict else _depth0_definitions(toks)
    names = [name for name, _ in defs]
    if len(set(names)) != len(names):
        raise ValueError('duplicate top-level function definition')
    return names, dict(defs)


def parse_definition(span, name):
    """解析单个顶层定义片段为 {params, varargs, body}；不支持→None。"""
    try:
        chunk = Parser(list(span) + [('eof', '')]).chunk()
    except (ValueError, IndexError):
        return None
    if len(chunk) != 1 or chunk[0][0] != 'function' or chunk[0][1] != name:
        return None
    stmt = chunk[0]
    return {'params': stmt[2], 'varargs': stmt[3], 'body': stmt[4]}


def lua_inventory(src, names, strict=True):
    """按名清单还原结构；顶层结构不合规→全部 None（调用方拒收）。"""
    try:
        order, spans = script_layout(src, strict)
    except (ValueError, IndexError):
        return {name: None for name in names}
    out = {}
    for name in names:
        out[name] = parse_definition(spans[name], name) if name in spans \
            else None
    return out


def header_count(src):
    """顶层定义计数（复核探针沿用的统计口径）。"""
    try:
        return len(script_layout(src, None)[0])
    except (ValueError, IndexError):
        return -1


def read_zip_lua(path):
    """读冻结 zip 中的一份 Lua 源（进程内缓存 zip 索引）。

    逐卡重新打开 zip 会把中央目录（1.3 万条）重扫一遍——全池因此多读十几 GB。
    只读句柄在进程内复用，返回字节不变。
    """
    global _zip
    if _zip is None:
        _zip = zipfile.ZipFile(ZIP)
    return _zip.read(path).decode('utf-8')


_zip = None
