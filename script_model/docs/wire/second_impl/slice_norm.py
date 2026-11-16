# -*- coding: utf-8 -*-
"""slice_norm — 把独立 AST 与生产 V2 节点归一成同一比较形。

归一形只表达语法事实（名字、字面量、常量引用、调用、成员、下标、二元/一元
运算），不求值、不推断类型。两边都用同一份归一规则，是为了让「实参表达式、
顺序、目标身份」可以逐项比对；规则本身不来自生产代码，也不写入任何生产表。

括号（Paren）在归一形里透明：源里的冗余括号在 V2 侧不存在，这里把它记为
括号消除，而不当成语义差异。
"""
NUMERIC_CHARS = set('0123456789.xXabcdefABCDEFpP+-')


def _LOOKS_NUMERIC(text):
    """V2 的 Lit 值可能是数字文本（含十六进制/浮点）或字符串内容。"""
    raw = str(text).strip()
    if not raw:
        return False
    if raw.lower().startswith('0x'):
        return True
    try:
        float(raw)
        return True
    except ValueError:
        return False


def _string_body(text):
    """带引号字面量 → 内容（去引号并还原常见转义，只用于比较）。"""
    raw = str(text)
    quotes = ('"', "'")
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in quotes:
        body = raw[1:-1]
        for esc, real in ((chr(92) + '"', '"'), (chr(92) + "'", "'"),
                          (chr(92) + 'n', chr(10)), (chr(92) + 't', chr(9)),
                          (chr(92) + chr(92), chr(92))):
            body = body.replace(esc, real)
        return body
    return raw


def _name(node):
    return node.get('id') or node.get('name') or ''


def number_value(text):
    """数字字面量 → (是否整数, 值或原文)；十六进制按整数读。"""
    raw = str(text).strip()
    try:
        if raw.lower().startswith('0x'):
            return True, int(raw, 16)
        if '.' in raw or 'e' in raw.lower() or 'p' in raw.lower():
            return False, float(raw)
        return True, int(raw)
    except ValueError:
        return None, raw


def mine_sig(node):
    """独立 AST 节点 → 归一形。"""
    if not isinstance(node, dict):
        return ('missing',)
    kind = node.get('kind')
    if kind == 'name':
        return ('name', node.get('name'))
    if kind == 'number':
        return ('lit',) + number_value(node.get('value'))
    if kind == 'string':
        return ('string', _string_body(node.get('text')))
    if kind == 'literal':
        value = node.get('value')
        if value == 'nil':
            return ('nil',)
        if value in ('true', 'false'):
            return ('bool', value == 'true')
        return ('lit', value)
    if kind == 'paren':
        return mine_sig(node.get('inner'))
    if kind == 'field':
        return ('field', mine_sig(node.get('obj')), node.get('name'))
    if kind == 'index':
        return ('index', mine_sig(node.get('obj')), mine_sig(node.get('key')))
    if kind == 'call':
        return ('call', mine_sig(node.get('callee')),
                tuple(mine_sig(a) for a in node.get('args') or ()))
    if kind == 'invoke':
        return ('invoke', mine_sig(node.get('obj')), node.get('method'),
                tuple(mine_sig(a) for a in node.get('args') or ()))
    if kind == 'binop':
        return ('binop', node.get('op'), mine_sig(node.get('lhs')),
                mine_sig(node.get('rhs')))
    if kind == 'unop':
        return ('unop', node.get('op'), mine_sig(node.get('operand')))
    if kind == 'table':
        return ('table', len(node.get('fields') or ()))
    if kind == 'function':
        return ('function', tuple(node.get('params') or ()))
    if kind == 'vararg':
        return ('vararg',)
    return ('unknown', kind)


def prod_sig(node):
    """生产 V2 节点 → 归一形（同一比较口径）。"""
    if not isinstance(node, dict):
        return ('missing',)
    kind = node.get('node')
    if kind == 'Name':
        return ('name', node.get('id') or node.get('name'))
    if kind == 'Lit':
        value = node.get('value')
        if isinstance(value, bool):
            return ('bool', value)
        if value is None or value == 'None':
            return ('nil',)            # V2 把 nil 存成 Lit+None
        if isinstance(value, str) and not _LOOKS_NUMERIC(value):
            return ('string', value)   # V2 把字符串字面量存成 Lit+内容
        return ('lit',) + number_value(value)
    if kind == 'Str':
        return ('string', node.get('value'))
    if kind == 'ConstRef':
        return ('name', node.get('name'))
    if kind == 'Paren':
        return prod_sig(node.get('inner') or node.get('expr'))
    if kind == 'Field':
        return ('field', prod_sig(node.get('obj')), node.get('name'))
    if kind in ('Index', 'DynIndex'):
        return ('index', prod_sig(node.get('obj')),
                prod_sig(node.get('key') or node.get('index')))
    if kind == 'Call':
        return ('call', prod_sig(node.get('callee')),
                tuple(prod_sig(a) for a in node.get('args') or ()))
    if kind == 'Invoke':
        return ('invoke', prod_sig(node.get('obj')), node.get('method'),
                tuple(prod_sig(a) for a in node.get('args') or ()))
    if kind == 'BinOp':
        return ('binop', node.get('op'), prod_sig(node.get('lhs')),
                prod_sig(node.get('rhs')))
    if kind == 'UnOp':
        return ('unop', node.get('op'),
                prod_sig(node.get('operand') or node.get('expr')))
    if kind in ('Table', 'TableLit'):
        return ('table', len(node.get('items') or node.get('entries') or
                             node.get('fields') or ()))
    if kind in ('FunctionLit', 'FuncLit'):
        return ('function', tuple(node.get('params') or ()))
    if kind == 'Vararg':
        return ('vararg',)
    return ('unknown', kind)


def flatten(sig, out):
    """归一形 → 可读文本行（差异报告用）。"""
    if not isinstance(sig, tuple):
        out.append(repr(sig))
        return
    out.append(sig[0])
    for part in sig[1:]:
        if isinstance(part, tuple):
            flatten(part, out)
        elif isinstance(part, (list, tuple)):
            for sub in part:
                flatten(sub, out)
        else:
            out.append(f'  {part}')
