# -*- coding: utf-8 -*-
"""correspondence_map — 源码 AST → V2 指针（P-1..P-6 的可执行版，限定本批形态）。

V2 字段名来自固定 schema `script_model/format/schema/atom_effect_v2.schema.json`
（由 `test_correspondence_map.py` 钉住）。表外形态记 `mapping_undefined:<kind>`，
不猜；调用点同时记录形状与逐字实参，供上层的对应判据使用。
"""
from . import correspondence_map_call as map_call
from second_impl import lua_parse_stmt

FUNC_KINDS = ('function_def', 'local_function')
STMT_LEAF = {'break': 'BreakStep', 'goto': 'GotoStep', 'label': 'LabelStep'}
STMT_KIND = {'local': 'LocalAssign', 'assign': 'Assign',
             'call_stmt': 'CallStep', 'return': 'ReturnStep', 'if': 'IfStep',
             'while': 'WhileStep', 'repeat': 'RepeatStep',
             'for_num': 'ForNumStep', 'for_in': 'ForInStep', 'do': 'DoStep'}
EXPR_KIND = {'name': 'Name', 'number': 'Lit', 'string': 'Lit',
             'literal': 'Lit', 'vararg': 'Vararg', 'binop': 'BinOp',
             'unop': 'UnOp', 'paren': 'Paren', 'function': 'FuncLit',
             'table': 'TableLit', 'field': 'Field', 'index': 'DynIndex',
             'invoke': 'Invoke', 'call': 'Call'}


class Mapper:

    def __init__(self, consts=None):
        self.consts = consts or frozenset()
        self.calls = []
        self.nodes = []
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
                self.nodes.append({'ptr': f'/functions/{name}',
                                   'v2_kind': 'FunctionDef',
                                   'line': stmt.get('line')})
                self.block(stmt.get('body') or [],
                           f'/functions/{name}/body', name)
            else:
                self.stmt(stmt, f'/top_body/body/{index}', None)
                index += 1
        return {'calls': self.calls, 'nodes': self.nodes,
                'unmapped': self.unmapped, 'top_names': self.top_names,
                'nested_names': self.nested_names}

    def _skip(self, kind, function, line):
        self.unmapped.append({'kind': kind, 'function': function, 'line': line})

    # -- 语句 -------------------------------------------------------------
    def block(self, statements, ptr, function):
        for index, stmt in enumerate(statements):
            self.stmt(stmt, f'{ptr}/body/{index}', function)

    def stmt(self, node, ptr, function):
        kind = node.get('kind')
        line = node.get('line')
        if kind in STMT_KIND:
            self.nodes.append({'ptr': ptr, 'v2_kind': STMT_KIND[kind],
                               'line': line})
        if kind == 'local' or kind == 'assign':
            for slot, value in enumerate(node.get('values') or []):
                self.expr(value, f'{ptr}/values/{slot}', function, line)
            for slot, target in enumerate(node.get('targets') or []):
                self.expr(target, f'{ptr}/targets/{slot}', function, line)
            return
        if kind == 'call_stmt':
            self.expr(node.get('expr') or {}, f'{ptr}/expr', function, line)
            return
        if kind == 'return':
            for slot, value in enumerate(node.get('exprs') or []):
                self.expr(value, f'{ptr}/values/{slot}', function, line)
            return
        if kind == 'if':
            for index, branch in enumerate(node.get('branches') or []):
                base = f'{ptr}/branches/{index}'
                self.nodes.append({'ptr': base, 'v2_kind': 'Branch',
                                   'line': branch.get('cond', {}).get('line')})
                self.expr(branch.get('cond') or {}, f'{base}/cond',
                          function, line)
                self.block(branch.get('body') or [], f'{base}/body', function)
            if node.get('orelse') is not None:
                self.block(node['orelse'], f'{ptr}/orelse', function)
            return
        if kind == 'while':
            self.expr(node.get('cond') or {}, f'{ptr}/cond', function, line)
            self.block(node.get('body') or [], f'{ptr}/body', function)
            return
        if kind == 'repeat':
            self.block(node.get('body') or [], f'{ptr}/body', function)
            self.expr(node.get('cond') or {}, f'{ptr}/cond', function, line)
            return
        if kind == 'for_num':
            exprs = node.get('exprs') or []
            for name, slot in (('start', 0), ('stop', 1), ('step', 2)):
                if slot < len(exprs):
                    self.expr(exprs[slot], f'{ptr}/{name}', function, line)
            self.block(node.get('body') or [], f'{ptr}/body', function)
            return
        if kind == 'for_in':
            for slot, value in enumerate(node.get('exprs') or []):
                self.expr(value, f'{ptr}/iter_exprs/{slot}', function, line)
            self.block(node.get('body') or [], f'{ptr}/body', function)
            return
        if kind == 'do':
            self.block(node.get('body') or [], f'{ptr}/body', function)
            return
        if kind in FUNC_KINDS:
            self.nested_names.add(node.get('name') or '')
            self.nodes.append({'ptr': ptr, 'v2_kind': 'LocalFuncDef',
                               'line': line})
            self.expr({'kind': 'function', 'body': node.get('body') or [],
                       'line': line}, f'{ptr}/func', function, line)
            return
        if kind in STMT_LEAF:
            self.nodes.append({'ptr': ptr, 'v2_kind': STMT_LEAF[kind],
                               'line': line})
            return
        self._skip('stmt:' + str(kind), function, line)

    # -- 表达式 -----------------------------------------------------------
    def expr(self, node, ptr, function, stmt_line):
        kind = node.get('kind')
        if kind in EXPR_KIND:
            self.nodes.append({'ptr': ptr, 'v2_kind': EXPR_KIND[kind],
                               'line': stmt_line})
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
            self.block(node.get('body') or [], f'{ptr}/body', function)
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
                self.consts))
            self.expr(node.get('obj') or {}, f'{ptr}/obj', function, stmt_line)
            self._args(node, ptr, function, stmt_line)
            return
        if kind == 'call':
            self.calls.append(map_call.record(
                node, ptr, function, stmt_line, 'Call', map_call.shape(node),
                self.consts))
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
