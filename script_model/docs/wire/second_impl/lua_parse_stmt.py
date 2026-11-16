# -*- coding: utf-8 -*-
"""lua_parse_stmt — 独立 Lua 语句/块解析（挂在 lua_expr 的 Parser 上）。

语句节点同样保留 `text`（源串切片）与 `line`，供逐源核对实质内容；块结构用
`body`（语句列表）与 `branches`（if 的条件 + 块）表达，循环单独成节点。
"""
from . import lua_expr, lua_parse_simple


def _span(parser, start_tok):
    end = parser.toks[parser.pos - 1]
    return {'text': parser.src[start_tok[3]:end[4]], 'line': start_tok[2]}


def block(parser, stop=('end', 'else', 'elseif', 'until')):
    stmts = []
    while True:
        tok = parser.peek()
        if tok[0] == 'eof' or tok[1] in stop:
            return stmts
        if tok[1] == ';':
            parser.take()
            continue
        stmt = statement(parser)
        if stmt is not None:
            stmts.append(stmt)


def statement(parser):
    tok = parser.peek()
    word = tok[1]
    handler = _HANDLERS.get(word)
    if handler is not None:
        return handler(parser, tok)
    return lua_parse_simple._assignment_or_call(parser, tok)


def _if(parser, start):
    parser.take('if')
    branches = []
    cond = parser.expr()
    parser.expect('then')
    branches.append({'cond': cond, 'body': block(parser)})
    while parser.at('elseif'):
        parser.take()
        cond = parser.expr()
        parser.expect('then')
        branches.append({'cond': cond, 'body': block(parser)})
    orelse = None
    if parser.at('else'):
        parser.take()
        orelse = block(parser, stop=('end',))
    parser.expect('end')
    node = {'kind': 'if', 'branches': branches, 'orelse': orelse}
    node.update(_span(parser, start))
    return node


def _while(parser, start):
    parser.take('while')
    cond = parser.expr()
    parser.expect('do')
    body = block(parser)
    parser.expect('end')
    node = {'kind': 'while', 'cond': cond, 'body': body}
    node.update(_span(parser, start))
    return node


def _repeat(parser, start):
    parser.take('repeat')
    body = block(parser)
    parser.expect('until')
    cond = parser.expr()
    node = {'kind': 'repeat', 'cond': cond, 'body': body}
    node.update(_span(parser, start))
    return node


def _for(parser, start):
    parser.take('for')
    names = [parser.take()[1]]
    while parser.at(','):
        parser.take()
        names.append(parser.take()[1])
    if parser.at('='):
        parser.take()
        exprs = [parser.expr()]
        while parser.at(','):
            parser.take()
            exprs.append(parser.expr())
        kind = 'for_num'
    else:
        parser.expect('in')
        exprs = [parser.expr()]
        while parser.at(','):
            parser.take()
            exprs.append(parser.expr())
        kind = 'for_in'
    parser.expect('do')
    body = block(parser)
    parser.expect('end')
    node = {'kind': kind, 'names': names, 'exprs': exprs, 'body': body}
    node.update(_span(parser, start))
    return node


_HANDLERS = {
    'if': _if, 'while': _while, 'repeat': _repeat, 'for': _for,
    'do': lua_parse_simple._do, 'function': lua_parse_simple._function,
    'local': lua_parse_simple._local, 'return': lua_parse_simple._return,
    'break': lua_parse_simple._break, 'goto': lua_parse_simple._goto,
    '::': lua_parse_simple._label,
}


def parse(src):
    """整份源码 → 顶层语句列表（带逐节点原文与行号）。"""
    from . import lua_lex
    toks = lua_lex.tokens(src)
    parser = lua_expr.Parser(src, toks)
    body = block(parser, stop=())
    if parser.peek()[0] != 'eof':
        raise lua_expr.ParseError(f'trailing {parser.peek()[1]!r} at line '
                                  f'{parser.peek()[2]}')
    return body
