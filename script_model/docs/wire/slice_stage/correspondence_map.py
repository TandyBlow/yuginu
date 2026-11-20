# -*- coding: utf-8 -*-
"""correspondence_map — 源码 AST → V2 指针（P-1..P-6 的可执行版，限定本批形态）。

V2 字段名来自固定 schema `script_model/format/schema/atom_effect_v2.schema.json`
（由 `test_correspondence_map.py` 钉住）。表外形态记 `mapping_undefined:<kind>`，
不猜；调用点同时记录形状与逐字实参，供上层的对应判据使用。
"""
from . import correspondence_map_call as map_call
from .correspondence_map_const import EXPR_KIND, FUNC_KINDS
from .correspondence_map_stmt import StatementMixin
from second_impl import lua_parse_stmt

class Mapper(StatementMixin):

    def __init__(self, consts=None):
        self.consts = consts or frozenset()
        self.calls = []
        self.nodes = []
        self.locals = []
        self.assigns = []
        self.functions = {}
        self.lambda_depth = 0
        self.unmapped = []
        self.top_names = set()
        self.nested_names = set()

    # -- 入口 -------------------------------------------------------------
    def run(self, src):
        body = lua_parse_stmt.parse(src)
        index = 0
        for stmt in body:
            if stmt.get('kind') in FUNC_KINDS:
                name = stmt.get('name') or ''
                self.top_names.add(name)
                self.functions[name] = list(stmt.get('params') or [])
                self.nodes.append({'ptr': f'/functions/{name}',
                                   'v2_kind': 'FunctionDef',
                                   'line': stmt.get('line')})
                self.block(stmt.get('body') or [],
                           f'/functions/{name}/body', name)
            else:
                self.stmt(stmt, f'/top_body/body/{index}', None)
                index += 1
        return {'calls': self.calls, 'nodes': self.nodes,
                'locals': self.locals, 'assigns': self.assigns,
                'functions': self.functions,
                'unmapped': self.unmapped, 'top_names': self.top_names,
                'nested_names': self.nested_names}

    def _skip(self, kind, function, line):
        self.unmapped.append({'kind': kind, 'function': function, 'line': line})

    # -- 语句 -------------------------------------------------------------
    def block(self, statements, ptr, function):
        for index, stmt in enumerate(statements):
            self.stmt(stmt, f'{ptr}/body/{index}', function)

    @staticmethod
    def _value_ptr(stmt_ptr, slot, values, targets):
        if values == targets:
            return f'{stmt_ptr}/values/{slot}'
        if values == 1 and targets == 1:
            return f'{stmt_ptr}/values/0'
        return None

    # -- 表达式 -----------------------------------------------------------
    def expr(self, node, ptr, function, stmt_line):
        kind = node.get('kind')
        if kind in EXPR_KIND:
            info = {'ptr': ptr, 'v2_kind': EXPR_KIND[kind], 'line': stmt_line}
            if kind in ('binop', 'unop'):
                info['op'] = node.get('op')
            elif kind == 'name':
                info['name'] = node.get('name')
            self.nodes.append(info)
        if kind in ('name', 'number', 'string', 'literal', 'vararg'):
            return
        if kind == 'binop':
            self.expr(node.get('lhs') or {}, f'{ptr}/lhs', function, stmt_line)
            self.expr(node.get('rhs') or {}, f'{ptr}/rhs', function, stmt_line)
            return
        if kind == 'unop':
            self.expr(node.get('operand') or {}, f'{ptr}/operand',
                      function, stmt_line)
            return
        if kind == 'paren':
            self.expr(node.get('inner') or {}, f'{ptr}/expr', function, stmt_line)
            return
        if kind == 'function':
            self.lambda_depth += 1
            self.block(node.get('body') or [], f'{ptr}/body', function)
            self.lambda_depth -= 1
            return
        if kind == 'table':
            for slot, entry in enumerate(node.get('fields') or []):
                base = f'{ptr}/entries/{slot}'
                self.nodes.append({'ptr': base, 'v2_kind': 'TableEntry',
                                   'line': stmt_line})
                if entry.get('kind') == 'item':
                    self.expr(entry.get('value') or {}, f'{base}/value',
                              function, stmt_line)
                elif entry.get('kind') == 'index_field':
                    self.expr(entry.get('key') or {}, f'{base}/key',
                              function, stmt_line)
                    self.expr(entry.get('value') or {}, f'{base}/value',
                              function, stmt_line)
                else:
                    self._skip('table_name_field', function, node.get('line'))
            return
        if kind == 'field':
            self.expr(node.get('obj') or {}, f'{ptr}/obj', function, stmt_line)
            return
        if kind == 'index':
            self.expr(node.get('obj') or {}, f'{ptr}/obj', function, stmt_line)
            self.expr(node.get('key') or {}, f'{ptr}/key', function, stmt_line)
            return
        if kind == 'invoke':
            self.calls.append(map_call.record(
                node, ptr, function, stmt_line, 'Invoke', 'invoke',
                self.consts, self.lambda_depth))
            self.expr(node.get('obj') or {}, f'{ptr}/obj', function, stmt_line)
            self._args(node, ptr, function, stmt_line)
            return
        if kind == 'call':
            self.calls.append(map_call.record(
                node, ptr, function, stmt_line, 'Call', map_call.shape(node),
                self.consts, self.lambda_depth))
            self.expr(node.get('callee') or {}, f'{ptr}/callee',
                      function, stmt_line)
            self._args(node, ptr, function, stmt_line)
            return
        self._skip('expr:' + str(kind), function, node.get('line'))

    def _args(self, node, ptr, function, stmt_line):
        for slot, arg in enumerate(node.get('args') or []):
            self.expr(arg, f'{ptr}/args/{slot}', function, stmt_line)

def map_tree(src, consts=None):
    return Mapper(consts).run(src)
