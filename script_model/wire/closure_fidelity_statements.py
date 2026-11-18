# -*- coding: utf-8 -*-
"""closure_fidelity_statements — Lua 语句层解析。"""
from .closure_fidelity_parse import ExprParser
from .closure_fidelity_tokens import ENDERS


class Parser(ExprParser):
    """语句层：块归属/分支/循环/返回。"""

    def chunk(self):
        out = []
        while not self.at('eof'):
            stmt = self.statement()
            if stmt != ['noop']:  # `;` 是空语句，不属冻结清单的语句种类
                out.append(stmt)
        return out

    def block(self):
        out = []
        while True:
            tok = self.peek()
            if tok[0] == 'eof' or (tok[0] == 'kw' and tok[1] in ENDERS):
                return out
            stmt = self.statement()
            if stmt != ['noop']:
                out.append(stmt)

    def statement(self):
        tok = self.peek()
        if tok == ('op', ';'):
            self.next()
            return ['noop']
        if tok == ('kw', 'local'):
            return self.local_stat()
        if tok == ('kw', 'if'):
            return self.if_stat()
        if tok == ('kw', 'while'):
            return self.while_stat()
        if tok == ('kw', 'repeat'):
            return self.repeat_stat()
        if tok == ('kw', 'for'):
            return self.for_stat()
        if tok == ('kw', 'do'):
            return self.do_stat()
        if tok == ('kw', 'break'):
            self.next()
            return ['break']
        if tok == ('kw', 'goto'):
            self.next()
            return ['goto', self.expect('name')[1]]
        if tok == ('op', '::'):
            self.next()
            name = self.expect('name')[1]
            self.expect('op', '::')
            return ['label', name]
        if tok == ('kw', 'return'):
            return self.return_stat()
        if tok == ('kw', 'function'):
            return self.function_stat()
        return self.expr_stat()

    def namelist(self):
        names = [self.expect('name')[1]]
        while self.accept('op', ','):
            names.append(self.expect('name')[1])
        return names

    def local_stat(self):
        self.expect('kw', 'local')
        if self.accept('kw', 'function'):
            name = self.expect('name')[1]
            params, varargs = self.func_params()
            saved, self.locals = self.locals, set(params) | {name}
            body = self.block()
            self.locals = saved
            self.expect('kw', 'end')
            return ['function', name, params, varargs, body]
        names = self.namelist()
        values = self.explist() if self.accept('op', '=') else []
        self.locals.update(names)
        return ['local', names, values]

    def if_stat(self):
        self.expect('kw', 'if')
        branches = []
        cond = self.expr()
        self.expect('kw', 'then')
        branches.append([cond, self.block()])
        while self.accept('kw', 'elseif'):
            cond = self.expr()
            self.expect('kw', 'then')
            branches.append([cond, self.block()])
        orelse = None
        if self.accept('kw', 'else'):
            orelse = self.block()
        self.expect('kw', 'end')
        return ['if', branches, orelse]

    def while_stat(self):
        self.expect('kw', 'while')
        cond = self.expr()
        self.expect('kw', 'do')
        body = self.block()
        self.expect('kw', 'end')
        return ['while', cond, body]

    def repeat_stat(self):
        self.expect('kw', 'repeat')
        body = self.block()
        self.expect('kw', 'until')
        return ['repeat', body, self.expr()]

    def do_stat(self):
        self.expect('kw', 'do')
        body = self.block()
        self.expect('kw', 'end')
        return ['do', body]

    def for_stat(self):
        self.expect('kw', 'for')
        first = self.expect('name')[1]
        if self.accept('op', '='):
            start = self.expr()
            self.expect('op', ',')
            stop = self.expr()
            step = self.expr() if self.accept('op', ',') else None
            self.locals.add(first)
            self.expect('kw', 'do')
            body = self.block()
            self.expect('kw', 'end')
            return ['fornum', first, start, stop, step, body]
        names = [first]
        while self.accept('op', ','):
            names.append(self.expect('name')[1])
        self.expect('kw', 'in')
        iters = self.explist()
        self.locals.update(names)
        self.expect('kw', 'do')
        body = self.block()
        self.expect('kw', 'end')
        return ['forin', names, iters, body]

    def return_stat(self):
        self.expect('kw', 'return')
        tok = self.peek()
        if tok[0] == 'eof' or tok == ('op', ';') or (
                tok[0] == 'kw' and tok[1] in ENDERS):
            return ['return', []]
        return ['return', self.explist()]

    def func_params(self):
        self.expect('op', '(')
        params, varargs = [], False
        if not self.at('op', ')'):
            while True:
                if self.accept('op', '...'):
                    varargs = True
                    break
                params.append(self.expect('name')[1])
                if not self.accept('op', ','):
                    break
        self.expect('op', ')')
        return params, varargs

    def function_stat(self):
        self.expect('kw', 'function')
        name = self.expect('name')[1]
        while self.accept('op', '.'):
            name += '.' + self.expect('name')[1]
        params, varargs = self.func_params()
        saved, self.locals = self.locals, set(params)
        body = self.block()
        self.locals = saved
        self.expect('kw', 'end')
        return ['function', name, params, varargs, body]

    def function_expr(self):
        params, varargs = self.func_params()
        saved, self.locals = self.locals, set(params)
        body = self.block()
        self.locals = saved
        self.expect('kw', 'end')
        return ['funclit', params, varargs, body]

    def expr_stat(self):
        first = self.prefix_expr()
        if self.at('op', '=') or self.at('op', ','):
            targets = [self.lvalue(first)]
            while self.accept('op', ','):
                targets.append(self.lvalue(self.prefix_expr()))
            self.expect('op', '=')
            return ['assign', targets, self.explist()]
        if first[0] not in ('call', 'method'):
            raise ValueError('expression statement is not a call')
        return ['callstmt', first]
