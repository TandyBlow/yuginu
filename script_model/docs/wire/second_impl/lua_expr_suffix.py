# -*- coding: utf-8 -*-
"""lua_expr_suffix — 调用实参与函数体解析（挂在 lua_expr.Parser 上）。

拆出来只为一文件一职责与行数上限；逻辑与 lua_expr 同一口径，共享同一个 token
游标与错误类型。
"""


def callargs(self):
    tok = self.peek()
    if tok[1] == '(':
        self.take()
        args = []
        while not self.at(')'):
            args.append(self.expr())
            if self.at(','):
                self.take()
            elif not self.at(')'):
                raise self.ParseError(
                    f'arg separator at line {self.peek()[2]}')
        self.take(')')
        return args
    if tok[1] == '{':
        return [self.table()]
    if tok[0] == 'string':
        self.take()
        return [{'kind': 'string', 'text': tok[1], 'line': tok[2]}]
    raise self.ParseError(f'bad call args at line {tok[2]}')


def funcbody(self):
    start = self.peek()
    self.expect('(')
    params, vararg = [], False
    while not self.at(')'):
        tok = self.take()
        if tok[1] == '...':
            vararg = True
        elif tok[0] == 'name':
            params.append(tok[1])
        else:
            raise self.ParseError(f'bad param {tok[1]!r} at line {tok[2]}')
        if self.at(','):
            self.take()
    self.take(')')
    from . import lua_parse_stmt
    body = lua_parse_stmt.block(self)
    self.expect('end')
    return {'params': params, 'vararg': vararg, 'body': body,
            'text': self.src[start[3]:self.toks[self.pos - 1][4]],
            'line': start[2]}


def attach(parser_cls):
    """把两个解析动作绑到 Parser 类上（保留同一 self/错误类型）。"""
    parser_cls.callargs = callargs
    parser_cls.funcbody = funcbody
    return parser_cls
