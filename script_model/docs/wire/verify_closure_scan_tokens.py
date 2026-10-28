# -*- coding: utf-8 -*-
"""verify_closure_scan_tokens — 词法常量与字面量规范形。"""

import re

CONST_NAME = re.compile(r'[A-Z][A-Z0-9_]*\Z')
BIN = {'or': (1, 2), 'and': (2, 3),
       '<': (3, 4), '>': (3, 4), '<=': (3, 4), '>=': (3, 4),
       '~=': (3, 4), '==': (3, 4),
       '|': (4, 5), '~': (5, 6), '&': (6, 7),
       '<<': (7, 8), '>>': (7, 8),
       '..': (9, 8), '+': (10, 11), '-': (10, 11),
       '*': (11, 12), '/': (11, 12), '//': (11, 12), '%': (11, 12),
       '^': (14, 13)}
UNARY_PREC = 12
ENDERS = {'end', 'else', 'elseif', 'until'}
LITERALS = {'true': True, 'false': False, 'nil': None}


def lit(value):
    if value is None:
        return ['nil']
    if isinstance(value, bool):
        return ['bool', value]
    if isinstance(value, (int, float)):
        return ['num', str(value)]
    return ['str', value]


def is_binop(tok):
    return (tok[0] == 'op' and tok[1] in BIN) or         (tok[0] == 'kw' and tok[1] in ('and', 'or'))


def normalize_num(text):
    try:
        val = float(text)
    except ValueError:
        return text
    if val.is_integer():
        return str(int(val))
    return repr(val)


