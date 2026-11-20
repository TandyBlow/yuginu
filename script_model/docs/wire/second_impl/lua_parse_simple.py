# -*- coding: utf-8 -*-
"""lua_parse_simple — 独立 Lua 简单语句解析（do/function/local/return/…）。

与 lua_parse_stmt 分工：块控制流（if/while/for/repeat）在那边，这里只处理不需要
额外块结构的语句；节点仍保留逐字原文与行号。
"""
from . import lua_expr, lua_parse_stmt


def _span(parser, start_tok):
    end = parser.toks[parser.pos - 1]
    return {'text': parser.src[start_tok[3]:end[4]], 'line': start_tok[2]}


def _do(parser, start):
    parser.take('do')
    body = lua_parse_stmt.block(parser)
    parser.expect('end')
    node = {'kind': 'do', 'body': body}
    node.update(_span(parser, start))
    return node


def _function(parser, start):
    parser.take('function')
    names = [parser.take()[1]]
    while parser.at('.'):
        parser.take()
        names.append(parser.take()[1])
    method = None
    if parser.at(':'):
        parser.take()
        method = parser.take()[1]
    body = parser.funcbody()
    node = {'kind': 'function_def', 'name': '.'.join(names), 'method': method,
            'params': body['params'], 'vararg': body.get('vararg', False),
            'body': body['body']}
    node.update(_span(parser, start))
    return node


def _local(parser, start):
    parser.take('local')
    if parser.at('function'):
        parser.take()
        name = parser.take()[1]
        body = parser.funcbody()
        node = {'kind': 'local_function', 'name': name,
                'params': body['params'], 'vararg': body.get('vararg', False),
                'body': body['body']}
        node.update(_span(parser, start))
        return node
    names = [parser.take()[1]]
    while parser.at(','):
        parser.take()
        names.append(parser.take()[1])
    values = []
    if parser.at('='):
        parser.take()
        values = [parser.expr()]
        while parser.at(','):
            parser.take()
            values.append(parser.expr())
    node = {'kind': 'local', 'names': names, 'values': values}
    node.update(_span(parser, start))
    return node


def _return(parser, start):
    parser.take('return')
    exprs = []
    if parser.peek()[1] not in ('end', 'else', 'elseif', 'until', ';') and \
            parser.peek()[0] != 'eof':
        exprs = [parser.expr()]
        while parser.at(','):
            parser.take()
            exprs.append(parser.expr())
    if parser.at(';'):
        parser.take()
    node = {'kind': 'return', 'exprs': exprs}
    node.update(_span(parser, start))
    return node


def _break(parser, start):
    parser.take('break')
    node = {'kind': 'break'}
    node.update(_span(parser, start))
    return node


def _goto(parser, start):
    parser.take('goto')
    label = parser.take()[1]
    node = {'kind': 'goto', 'label': label}
    node.update(_span(parser, start))
    return node


def _label(parser, start):
    parser.take('::')
    name = parser.take()[1]
    parser.expect('::')
    node = {'kind': 'label', 'name': name}
    node.update(_span(parser, start))
    return node


def _assignment_or_call(parser, start):
    first = parser.prefix()
    if parser.at('=') or parser.at(','):
        targets = [first]
        while parser.at(','):
            parser.take()
            targets.append(parser.prefix())
        parser.expect('=')
        values = [parser.expr()]
        while parser.at(','):
            parser.take()
            values.append(parser.expr())
        node = {'kind': 'assign', 'targets': targets, 'values': values}
        node.update(_span(parser, start))
        return node
    node = {'kind': 'call_stmt', 'expr': first}
    node.update(_span(parser, start))
    return node


