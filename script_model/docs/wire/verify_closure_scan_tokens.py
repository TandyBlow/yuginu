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
        val = float(int(text, 0)) if text[:2].lower() == '0x' \
            else float(text)
    except ValueError:
        return text
    if val.is_integer():
        return str(int(val))
    return repr(val)


KEYWORDS = {'and', 'break', 'do', 'else', 'elseif', 'end', 'false', 'for',
            'function', 'goto', 'if', 'in', 'local', 'nil', 'not', 'or',
            'repeat', 'return', 'then', 'true', 'until', 'while'}
OPS = ('...', '..', '==', '~=', '<=', '>=', '//', '<<', '>>', '::', '+',
       '-', '*', '/', '%', '^', '#', '&', '~', '|', '<', '>', '=', '(',
       ')', '{', '}', '[', ']', ';', ':', ',', '.')
OPENER = {'function', 'if', 'do', 'repeat'}
CLOSER = {'end', 'until'}


def tokenize(src):
    toks, i, n = [], 0, len(src)
    while i < n:
        ch = src[i]
        if ch in ' \t\r\n':
            i += 1
            continue
        if src.startswith('--', i):
            if src.startswith('--[[', i):
                end = src.find(']]', i + 4)
                i = n if end < 0 else end + 2
            else:
                end = src.find('\n', i)
                i = n if end < 0 else end + 1
            continue
        if ch in '"\'':
            j, buf = i + 1, []
            while j < n and src[j] != ch:
                if src[j] == '\\':
                    buf.append(src[j + 1] if j + 1 < n else '')
                    j += 2
                else:
                    buf.append(src[j])
                    j += 1
            toks.append(('str', ''.join(buf)))
            i = j + 1
            continue
        if src.startswith('[[', i):
            end = src.find(']]', i + 2)
            toks.append(('str', src[i + 2:end]))
            i = end + 2
            continue
        if ch.isdigit():
            j = i
            while j < n and (src[j].isalnum() or src[j] == '.'):
                j += 1
            toks.append(('num', src[i:j]))
            i = j
            continue
        if ch.isalpha() or ch == '_':
            j = i
            while j < n and (src[j].isalnum() or src[j] == '_'):
                j += 1
            word = src[i:j]
            toks.append(('kw' if word in KEYWORDS else 'name', word))
            i = j
            continue
        for op in OPS:
            if src.startswith(op, i):
                toks.append(('op', op))
                i += len(op)
                break
        else:
            raise ValueError(f'unsupported char {ch!r}')
    toks.append(('eof', ''))
    return toks
