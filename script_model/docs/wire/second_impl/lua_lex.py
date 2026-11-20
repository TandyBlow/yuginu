# -*- coding: utf-8 -*-
"""lua_lex — 独立 Lua 词法器（只依赖标准库，与生产实现无共享代码）。

用途：为「从固定源码独立重算内容与关系」提供第一层输入。每个 token 记录
种类、原文、行号与在源串中的起止偏移，后续节点可以据此回取**逐字原文**，
用于核对实参表达式这类实质内容，而不是只比名字集合。

支持：短注释与长注释、单双引号字符串与转义、长括号字符串/注释、十六进制与
小数字面量、全部 Lua 5.1/5.4 关键字与运算符、换行计数。
不支持（遇到即报错，不猜）：未闭合的字符串或长括号。
"""
import re

KEYWORDS = {
    'and', 'break', 'do', 'else', 'elseif', 'end', 'false', 'for', 'function',
    'goto', 'if', 'in', 'local', 'nil', 'not', 'or', 'repeat', 'return',
    'then', 'true', 'until', 'while',
}

OPERATORS = ('...', '..', '==', '~=', '<=', '>=', '//', '::', '<<', '>>',
             '+', '-', '*', '/', '%', '^', '#', '&', '~', '|', '<', '>', '=',
             '(', ')', '{', '}', '[', ']', ';', ':', ',', '.')

_NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
_HEX = re.compile(r'0[xX][0-9A-Fa-f]+(\.[0-9A-Fa-f]*)?([pP][+-]?[0-9]+)?')
_DEC = re.compile(r'[0-9]+(\.[0-9]*)?([eE][+-]?[0-9]+)?|'
                  r'\.[0-9]+([eE][+-]?[0-9]+)?')


class LexError(ValueError):
    pass


def _long_bracket(src, i):
    """`[==[` 形式的长括号开头 → (等级, 内容起点) 或 None。"""
    if src[i] != '[':
        return None
    j, level = i + 1, 0
    while j < len(src) and src[j] == '=':
        level += 1
        j += 1
    if j < len(src) and src[j] == '[':
        return level, j + 1
    return None


def _skip_long(src, i, level, line):
    close = ']' + '=' * level + ']'
    end = src.find(close, i)
    if end < 0:
        raise LexError(f'unterminated long bracket at line {line}')
    return end + len(close), line + src.count('\n', i, end)


def tokens(src):
    """→ [(kind, text, line, start, end)]；kind ∈ name/keyword/number/string/
    op/eof。"""
    out, i, line = [], 0, 1
    size = len(src)
    while i < size:
        ch = src[i]
        if ch == '\n':
            line += 1
            i += 1
            continue
        if ch in ' \t\r\f\v':
            i += 1
            continue
        if src.startswith('--', i):
            bracket = _long_bracket(src, i + 2)
            if bracket is not None:
                i, line = _skip_long(src, bracket[1], bracket[0], line)
                continue
            end = src.find('\n', i)
            i = size if end < 0 else end
            continue
        if ch in '"\'':
            j, escaped = i + 1, False
            while j < size:
                if escaped:
                    escaped = False
                elif src[j] == '\\':
                    escaped = True
                elif src[j] == ch:
                    break
                j += 1
            if j >= size:
                raise LexError(f'unterminated string at line {line}')
            text = src[i:j + 1]
            out.append(('string', text, line, i, j + 1))
            line += text.count('\n')
            i = j + 1
            continue
        bracket = _long_bracket(src, i)
        if bracket is not None:
            level, start = bracket[1], bracket[1]
            end, endline = _skip_long(src, start, bracket[0], line)
            out.append(('string', src[i:end], line, i, end))
            line = endline
            i = end
            continue
        match = _NAME.match(src, i)
        if match:
            word = match.group(0)
            out.append(('keyword' if word in KEYWORDS else 'name', word, line,
                        i, match.end()))
            i = match.end()
            continue
        match = _HEX.match(src, i) or _DEC.match(src, i)
        if match and match.start() == i:
            out.append(('number', match.group(0), line, i, match.end()))
            i = match.end()
            continue
        for op in OPERATORS:
            if src.startswith(op, i):
                out.append(('op', op, line, i, i + len(op)))
                i += len(op)
                break
        else:
            raise LexError(f'unexpected char {ch!r} at line {line}')
    out.append(('eof', '', line, size, size))
    return out
