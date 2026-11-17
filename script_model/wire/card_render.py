# -*- coding: utf-8 -*-
"""card_render — V2 节点 → 可读 Lua 形（逐语句带源码行号标记）。

只做呈现，不做判据：渲染结果用于人工查看与抽审，不参与任何验收判定。
字面量按 V2 存储值照录（原拼写不在 V2 内，故十六进制会显示为十进制）。
"""
import json

NL = chr(10)

PREC = {'or': 1, 'and': 2, '<': 3, '>': 3, '<=': 3, '>=': 3, '~=': 3,
        '==': 3, '|': 4, '~': 5, '&': 6, '<<': 7, '>>': 7, '..': 8, '+': 9,
        '-': 9, '*': 10, '/': 10, '//': 10, '%': 10, '^': 12}
RIGHT = {'..', '^'}
UNARY_PREC = 11


def lit(value):
    if value is None:
        return 'nil'
    if value is True:
        return 'true'
    if value is False:
        return 'false'
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _wrap(text, prec, min_prec):
    return f'({text})' if prec < min_prec else text


def expr(node, min_prec=0):
    if not isinstance(node, dict):
        return '<none>'
    kind = node.get('node')
    if kind == 'Name':
        return node.get('id')
    if kind == 'ConstRef':
        return node.get('name')
    if kind == 'Lit':
        return lit(node.get('value'))
    if kind == 'Vararg':
        return '...'
    if kind == 'Paren':
        return f'({expr(node.get("expr"))})'
    if kind == 'Field':
        return f'{expr(node.get("obj"), 100)}.{node.get("name")}'
    if kind in ('Index', 'DynIndex'):
        return f'{expr(node.get("obj"), 100)}[{expr(node.get("key"))}]'
    if kind == 'Call':
        args = ', '.join(expr(a) for a in node.get('args') or [])
        return _wrap(f'{expr(node.get("callee"), 100)}({args})', 100, min_prec)
    if kind == 'Invoke':
        args = ', '.join(expr(a) for a in node.get('args') or [])
        return _wrap(f'{expr(node.get("obj"), 100)}:{node.get("method")}'
                     f'({args})', 100, min_prec)
    if kind == 'TableLit':
        parts = []
        for entry in node.get('entries') or []:
            key = entry.get('key')
            value = expr(entry.get('value'))
            parts.append(f'{expr(key)}={value}' if key is not None else value)
        return '{' + ', '.join(parts) + '}'
    if kind == 'FuncLit':
        params = list(node.get('params') or [])
        if node.get('varargs'):
            params.append('...')
        body = block(node.get('body'), 1)
        return f"function({', '.join(params)})\n{body}end"
    if kind == 'BinOp':
        op = node.get('op')
        prec = PREC.get(op, 9)
        left = expr(node.get('lhs'), prec)
        right = expr(node.get('rhs'), prec + (0 if op in RIGHT else 1))
        text = f'{left} {op} {right}'
        return _wrap(text, prec, min_prec)
    if kind == 'UnOp':
        op = node.get('op')
        sep = ' ' if op == 'not' else ''
        text = f'{op}{sep}{expr(node.get("operand"), UNARY_PREC)}'
        return _wrap(text, UNARY_PREC, min_prec)
    return f'<{kind}>'


def block(node, indent=0):
    return ''.join(f'{line}\n' for line in stmt_lines(node, indent))


def stmt_lines(node, indent=0):
    if not isinstance(node, dict):
        return [f'<none>']
    kind = node.get('node')
    span = node.get('span')
    mark = f'  -- L{span}' if isinstance(span, int) else ''
    pad = '  ' * indent
    inner = indent + 1
    if kind == 'Block':
        out = []
        for step in node.get('body') or []:
            out.extend(stmt_lines(step, indent))
        return out
    if kind == 'LocalAssign':
        names = ', '.join(t.get('id') for t in node.get('targets') or []
                          if isinstance(t, dict))
        values = node.get('values') or []
        tail = f" = {', '.join(expr(v) for v in values)}" if values else ''
        return [f'{pad}local {names}{tail}{mark}']
    if kind == 'Assign':
        targets = ', '.join(expr(t) for t in node.get('targets') or [])
        values = ', '.join(expr(v) for v in node.get('values') or [])
        return [f'{pad}{targets} = {values}{mark}']
    if kind == 'CallStep':
        return [f'{pad}{expr(node.get("expr"))}{mark}']
    if kind == 'ReturnStep':
        values = node.get('values') or []
        tail = f" {', '.join(expr(v) for v in values)}" if values else ''
        return [f'{pad}return{tail}{mark}']
    if kind == 'IfStep':
        out = []
        for i, branch in enumerate(node.get('branches') or []):
            head = 'if' if i == 0 else 'elseif'
            out.append(f'{pad}{head} {expr(branch.get("cond"))} then{mark}')
            out.extend(stmt_lines(branch.get('body'), inner))
        orelse = node.get('orelse')
        if isinstance(orelse, dict):
            out.append(f'{pad}else')
            out.extend(stmt_lines(orelse, inner))
        out.append(f'{pad}end')
        return out
    if kind == 'WhileStep':
        out = [f'{pad}while {expr(node.get("cond"))} do{mark}']
        out.extend(stmt_lines(node.get('body'), inner))
        out.append(f'{pad}end')
        return out
    if kind == 'RepeatStep':
        out = [f'{pad}repeat{mark}']
        out.extend(stmt_lines(node.get('body'), inner))
        out.append(f'{pad}until {expr(node.get("cond"))}')
        return out
    if kind == 'ForNumStep':
        step = node.get('step')
        tail = f', {expr(step)}' if step is not None else ''
        out = [f'{pad}for {node.get("var")} = {expr(node.get("start"))}, '
               f'{expr(node.get("stop"))}{tail} do{mark}']
        out.extend(stmt_lines(node.get('body'), inner))
        out.append(f'{pad}end')
        return out
    if kind == 'ForInStep':
        targets = ', '.join(node.get('targets') or [])
        iters = ', '.join(expr(e) for e in node.get('iter_exprs') or [])
        out = [f'{pad}for {targets} in {iters} do{mark}']
        out.extend(stmt_lines(node.get('body'), inner))
        out.append(f'{pad}end')
        return out
    if kind == 'DoStep':
        out = [f'{pad}do{mark}']
        out.extend(stmt_lines(node.get('body'), inner))
        out.append(f'{pad}end')
        return out
    if kind == 'BreakStep':
        return [f'{pad}break{mark}']
    if kind == 'GotoStep':
        return [f'{pad}goto {node.get("label")}{mark}']
    if kind == 'LabelStep':
        return [f'{pad}::{node.get("label")}::{mark}']
    if kind == 'LocalFuncDef':
        func = node.get('func') or {}
        params = list(func.get('params') or [])
        if func.get('varargs'):
            params.append('...')
        out = [f"{pad}local function {node.get('name')}"
               f"({', '.join(params)}){mark}"]
        out.extend(stmt_lines(func.get('body'), inner))
        out.append(f'{pad}end')
        return out
    return [f'{pad}<{kind}>{mark}']


def function_text(name, fndef):
    params = list(fndef.get('params') or [])
    if fndef.get('varargs'):
        params.append('...')
    span = fndef.get('span')
    mark = f'  -- L{span}' if isinstance(span, int) else ''
    head = f"function {name}({', '.join(params)}){mark}"
    return f'{head}' + NL + block(fndef.get('body'), 1) + 'end'
