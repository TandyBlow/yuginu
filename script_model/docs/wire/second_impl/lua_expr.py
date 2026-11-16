# -*- coding: utf-8 -*-
"""lua_expr — 独立 Lua 表达式解析（优先级爬升，节点保留逐字原文）。

节点统一为 dict：`kind` + 结构字段 + `text`（源串切片）+ `line`。表达式层面
只做语法事实，不求值、不推断类型，避免把「按名字猜」带进独立结果。
"""
from . import lua_lex
from . import lua_expr_suffix

BINPRI = {
    'or': (1, 1), 'and': (2, 2),
    '<': (3, 3), '>': (3, 3), '<=': (3, 3), '>=': (3, 3),
    '~=': (3, 3), '==': (3, 3),
    '|': (4, 4), '~': (5, 5), '&': (6, 6),
    '<<': (7, 7), '>>': (7, 7),
    '..': (9, 8),
    '+': (10, 10), '-': (10, 10),
    '*': (11, 11), '/': (11, 11), '//': (11, 11), '%': (11, 11),
    '^': (14, 13),
}
UNARY = {'not', '-', '#', '~'}
UNARY_PRI = 12


class ParseError(ValueError):
    pass


class Parser:
    """表达式解析器；由 lua_parse_stmt 驱动，共享同一个 token 游标。"""

    def __init__(self, src, toks):
        self.src = src
        self.toks = toks
        self.pos = 0

    # -- 游标 -------------------------------------------------------------
    def peek(self, offset=0):
        return self.toks[min(self.pos + offset, len(self.toks) - 1)]

    def at(self, text):
        tok = self.peek()
        return tok[1] == text

    def take(self, text=None):
        tok = self.peek()
        if text is not None and tok[1] != text:
            raise ParseError(f'expected {text!r} at line {tok[2]}, '
                             f'got {tok[1]!r}')
        self.pos += 1
        return tok

    def expect(self, text):
        return self.take(text)

    def _span(self, start_tok):
        end = self.toks[self.pos - 1]
        return {'text': self.src[start_tok[3]:end[4]], 'line': start_tok[2]}

    # -- 表达式 -----------------------------------------------------------
    def expr(self, limit=0):
        start = self.peek()
        if start[1] in UNARY:
            self.take()
            operand = self.expr(UNARY_PRI)
            left = {'kind': 'unop', 'op': start[1], 'operand': operand}
            left.update(self._span(start))
        else:
            left = self.simple()
        while True:
            tok = self.peek()
            if tok[1] not in BINPRI:  # and/or 在 Lua 里是关键字而非算符
                break
            left_pri, right_pri = BINPRI[tok[1]]
            if left_pri <= limit:
                break
            self.take()
            right = self.expr(right_pri)
            left = {'kind': 'binop', 'op': tok[1], 'lhs': left, 'rhs': right,
                    'text': self.src[start[3]:self.toks[self.pos - 1][4]],
                    'line': start[2]}
        return left

    def simple(self):
        tok = self.peek()
        if tok[0] == 'number':
            self.take()
            return {'kind': 'number', 'value': tok[1], 'text': tok[1],
                    'line': tok[2]}
        if tok[0] == 'string':
            self.take()
            return {'kind': 'string', 'text': tok[1], 'line': tok[2]}
        if tok[1] in ('nil', 'true', 'false'):
            self.take()
            return {'kind': 'literal', 'value': tok[1], 'text': tok[1],
                    'line': tok[2]}
        if tok[1] == '...':
            self.take()
            return {'kind': 'vararg', 'text': '...', 'line': tok[2]}
        if tok[1] == 'function':
            self.take()
            body = self.funcbody()
            return {'kind': 'function', 'params': body['params'],
                    'vararg': body.get('vararg', False),
                    'body': body['body'], 'text': body['text'],
                    'line': tok[2]}
        if tok[1] == '{':
            return self.table()
        return self.prefix()

    def table(self):
        start = self.take('{')
        fields = []
        while not self.at('}'):
            if self.at('['):
                self.take()
                key = self.expr()
                self.expect(']')
                self.expect('=')
                fields.append({'kind': 'index_field', 'key': key,
                               'value': self.expr()})
            elif self.peek()[0] == 'name' and self.peek(1)[1] == '=':
                name = self.take()
                self.take('=')
                fields.append({'kind': 'name_field', 'name': name[1],
                               'value': self.expr()})
            else:
                fields.append({'kind': 'item', 'value': self.expr()})
            if self.at(',') or self.at(';'):
                self.take()
            elif not self.at('}'):
                raise ParseError(f'table field separator at line '
                                 f'{self.peek()[2]}')
        self.take('}')
        node = {'kind': 'table', 'fields': fields}
        node.update(self._span(start))
        return node

    def prefix(self):
        start = self.peek()
        if start[1] == '(':
            self.take()
            inner = self.expr()
            self.expect(')')
            node = {'kind': 'paren', 'inner': inner}
            node.update(self._span(start))
        elif start[0] == 'name':
            self.take()
            node = {'kind': 'name', 'name': start[1], 'text': start[1],
                    'line': start[2]}
        else:
            raise ParseError(f'unexpected {start[1]!r} at line {start[2]}')
        return self.suffixes(node, start)

    def suffixes(self, node, start):
        while True:
            tok = self.peek()
            if tok[1] == '.':
                self.take()
                name = self.take()
                node = {'kind': 'field', 'obj': node, 'name': name[1],
                        'text': self.src[start[3]:name[4]], 'line': start[2]}
            elif tok[1] == '[':
                self.take()
                key = self.expr()
                self.expect(']')
                node = {'kind': 'index', 'obj': node, 'key': key,
                        'text': self.src[start[3]:self.toks[self.pos - 1][4]],
                        'line': start[2]}
            elif tok[1] == ':':
                self.take()
                name = self.take()
                args = self.callargs()
                node = {'kind': 'invoke', 'obj': node, 'method': name[1],
                        'args': args,
                        'text': self.src[start[3]:self.toks[self.pos - 1][4]],
                        'line': start[2]}
            elif tok[1] in ('(', '{') or tok[0] == 'string':
                args = self.callargs()
                node = {'kind': 'call', 'callee': node, 'args': args,
                        'text': self.src[start[3]:self.toks[self.pos - 1][4]],
                        'line': start[2]}
            else:
                return node


lua_expr_suffix.attach(Parser)
Parser.ParseError = ParseError
