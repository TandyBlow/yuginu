# -*- coding: utf-8 -*-
"""correspondence_map_const — 源码 kind 到 V2 kind 的对照表。"""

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
