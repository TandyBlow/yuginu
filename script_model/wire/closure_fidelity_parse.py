# -*- coding: utf-8 -*-
"""closure_fidelity_parse — Lua 子集表达式层解析（结构规范形）。

语句：local/赋值/调用语句/if(elseif/else)/for-in/return/function。
表达式：Name/ConstRef/Lit/BinOp/UnOp/Paren/Field/Index/方法调用/调用/表构造/
Vararg。子集外构造抛 ValueError，由调用方拒收。
"""
from .closure_fidelity_tokens import (BIN, CONST_NAME, LITERALS,
                                     UNARY_PREC, is_binop, lit, normalize_num)


class ExprParser:
    """表达式层：优先级、后缀、实参分组、表构造。"""
    def __init__(self, toks):
        self.toks = toks
        self.i = 0
        self.locals = set()

    def peek(self, k=0):
        return self.toks[min(self.i + k, len(self.toks) - 1)]

    def next(self):
        tok = self.toks[self.i]
        self.i += 1
        return tok

    def at(self, kind, value=None):
        tok = self.peek()
        return tok[0] == kind and (value is None or tok[1] == value)

    def accept(self, kind, value=None):
        if self.at(kind, value):
            return self.next()
        return None

    def expect(self, kind, value=None):
        if not self.at(kind, value):
            raise ValueError(f'expected {kind} {value!r}, got {self.peek()!r}')
        return self.next()

    def explist(self):
        out = [self.expr()]
        while self.accept('op', ','):
            out.append(self.expr())
        return out

    def expr(self, minprec=0):
        left = self.unary()
        while True:
            tok = self.peek()
            if not is_binop(tok):
                break
            lprec, rprec = BIN[tok[1]]
            if lprec < minprec:
                break
            op = self.next()[1]
            left = ['bin', op, left, self.expr(rprec)]
        return left

    def unary(self):
        tok = self.peek()
        if (tok[0] == 'op' and tok[1] in ('-', '#', '~')) or \
                tok == ('kw', 'not'):
            op = self.next()[1]
            return ['un', op, self.expr(UNARY_PREC)]
        return self.primary()

    def name_node(self, ident):
        if CONST_NAME.fullmatch(ident) and ident not in self.locals:
            return ['const', ident]
        return ['name', ident]

    def function_expr(self):
        raise ValueError('function literal unsupported')

    def primary(self):
        tok = self.next()
        if tok[0] == 'name':
            node = self.name_node(tok[1])
        elif tok == ('kw', 'function'):
            node = self.function_expr()
        elif tok[0] == 'num':
            node = ['num', normalize_num(tok[1])]
        elif tok[0] == 'str':
            node = ['str', tok[1]]
        elif tok[0] == 'kw' and tok[1] in LITERALS:
            node = lit(LITERALS[tok[1]])
        elif tok == ('op', '...'):
            node = ['vararg']
        elif tok == ('op', '('):
            inner = self.expr()
            self.expect('op', ')')
            node = inner if inner[0] in ('name', 'const', 'num', 'str',
                                         'bool', 'nil') else ['paren', inner]
        elif tok == ('op', '{'):
            node = self.table_body()
        else:
            raise ValueError(f'unexpected token {tok!r}')
        return self.suffix(node)

    def suffix(self, node):
        while True:
            tok = self.peek()
            if tok == ('op', '.'):
                self.next()
                node = ['field', node, self.expect('name')[1]]
            elif tok == ('op', '['):
                self.next()
                key = self.expr()
                self.expect('op', ']')
                node = ['index', node, key]
            elif tok == ('op', ':'):
                self.next()
                name = self.expect('name')[1]
                node = ['method', node, name, self.callargs()]
            elif tok[0] in ('op', 'str') and (
                    tok == ('op', '(') or tok == ('op', '{')
                    or tok[0] == 'str'):
                node = ['call', node, self.callargs()]
            else:
                return node

    def callargs(self):
        tok = self.peek()
        if tok == ('op', '('):
            self.next()
            args = [] if self.at('op', ')') else self.explist()
            self.expect('op', ')')
            return args
        if tok == ('op', '{'):
            return [self.table()]
        if tok[0] == 'str':
            return [['str', self.next()[1]]]
        raise ValueError(f'bad call args {tok!r}')

    def table(self):
        self.expect('op', '{')
        return self.table_body()

    def table_body(self):
        fields = []
        while not self.at('op', '}'):
            if self.accept('op', '['):
                key = self.expr()
                self.expect('op', ']')
                self.expect('op', '=')
                fields.append(['kv', key, self.expr()])
            elif self.at('name') and self.peek(1) == ('op', '='):
                key = ['str', self.next()[1]]
                self.next()
                fields.append(['kv', key, self.expr()])
            else:
                fields.append(['pos', self.expr()])
            if not (self.accept('op', ',') or self.accept('op', ';')):
                break
        self.expect('op', '}')
        return ['table', fields]

    def prefix_expr(self):
        tok = self.next()
        if tok[0] == 'name':
            node = self.name_node(tok[1])
        elif tok == ('op', '('):
            inner = self.expr()
            self.expect('op', ')')
            node = inner if inner[0] in ('name', 'const', 'num', 'str',
                                         'bool', 'nil') else ['paren', inner]
        else:
            raise ValueError(f'bad prefix {tok!r}')
        return self.suffix(node)

    def lvalue(self, node):
        if node[0] == 'const':
            return ['name', node[1]]
        return node
