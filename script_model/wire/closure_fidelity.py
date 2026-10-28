# -*- coding: utf-8 -*-
"""closure_fidelity — Lua 侧结构扫描：词法 + 函数体抽取 + 结构清单。

与 V2 树对账的规范形保留**块归属、实参分组、运算符、绑定目标、返回值
个数**：语句为嵌套列表，表达式为带运算符节点的树（不压平 if 子树、不丢
括号）。支持的构造之外的语法直接抛错→调用方拒收（子集外拒绝闭合）。
"""
import re
import zipfile

from .closure_fidelity_statements import Parser

ZIP = 'D:/software/MDPro3/Data/script.zip'
KEYWORDS = {'and', 'break', 'do', 'else', 'elseif', 'end', 'false', 'for',
            'function', 'goto', 'if', 'in', 'local', 'nil', 'not', 'or',
            'repeat', 'return', 'then', 'true', 'until', 'while'}
OPS = ('...', '..', '==', '~=', '<=', '>=', '//', '<<', '>>', '::', '+',
       '-', '*', '/', '%', '^', '#', '&', '~', '|', '<', '>', '=', '(',
       ')', '{', '}', '[', ']', ';', ':', ',', '.')
HEADER = re.compile(r'^\s*function\s+(?P<name>[\w.]+)\s*\(')
OPENER = re.compile(r'\b(function|if|for|while|repeat)\b')
CLOSER = re.compile(r'\b(end|until)\b')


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


def function_text(src, name):
    """从 `function <name>(` 行起按块关键字配对抽取函数原文。"""
    lines = src.splitlines(keepends=True)
    start = None
    for i, line in enumerate(lines):
        hit = HEADER.match(line)
        if hit and hit.group('name') == name:
            start = i
            break
    if start is None:
        return None
    depth = 0
    for i in range(start, len(lines)):
        code = lines[i].split('--', 1)[0]
        depth += len(OPENER.findall(code)) - len(CLOSER.findall(code))
        if code.strip().startswith('do'):
            depth += 1
        if depth <= 0:
            return ''.join(lines[start:i + 1])
    return None


def parse_function(src, name):
    """返回 {params, varargs, body}；不支持的构造→None（拒收）。"""
    text = function_text(src, name)
    if text is None:
        return None
    try:
        chunk = Parser(tokenize(text)).chunk()
    except (ValueError, IndexError):
        return None
    for stmt in chunk:
        if stmt[0] == 'function' and stmt[1] == name:
            return {'params': stmt[2], 'varargs': stmt[3], 'body': stmt[4]}
    return None


def lua_inventory(src, names):
    out = {}
    for name in names:
        out[name] = parse_function(src, name)
    return out


def read_zip_lua(path):
    with zipfile.ZipFile(ZIP) as z:
        return z.read(path).decode('utf-8')
