# -*- coding: utf-8 -*-
"""correspondence_map_stmt — 语句层映射（混入 Mapper）。"""
from .correspondence_map_const import FUNC_KINDS, STMT_KIND, STMT_LEAF


class StatementMixin:

    def stmt(self, node, ptr, function):
        kind = node.get('kind')
        line = node.get('line')
        if kind in STMT_KIND:
            self.nodes.append({'ptr': ptr, 'v2_kind': STMT_KIND[kind],
                               'line': line})
        if kind == 'local' or kind == 'assign':
            values = node.get('values') or []
            for slot, value in enumerate(values):
                self.expr(value, f'{ptr}/values/{slot}', function, line)
            if kind == 'local':
                for slot, name in enumerate(node.get('names') or []):
                    self.locals.append({
                        'name': name, 'function': function, 'line': line,
                        'stmt_ptr': ptr,
                        'value_ptr': self._value_ptr(ptr, slot, len(values),
                                                     len(node.get('names') or []))})
            else:
                targets = node.get('targets') or []
                for slot, target in enumerate(targets):
                    self.expr(target, f'{ptr}/targets/{slot}', function, line)
                    if target.get('kind') != 'name':
                        continue
                    self.assigns.append({
                        'name': target.get('name'), 'function': function,
                        'line': line, 'stmt_ptr': ptr,
                        'value_ptr': self._value_ptr(ptr, slot, len(values),
                                                     len(targets))})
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
