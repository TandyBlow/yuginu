# -*- coding: utf-8 -*-
"""closure_fidelity — 独立 Lua 侧语句/表达式清单扫描（不导入转换器 parser）。

verifier 自带扫描（不导入转换器 parser）：冻结 zip 原文 → 语句种类+表达式
记号序列；V2 树同维度展平；逐函数逐语句全等。本轮支持的子集：function/
local/assign/if（含一行式）/for-in/return/call 语句与 Name/ConstRef/Lit/
BinOp/Field/Index/DynIndex/Invoke/Call/TableLit/Vararg 表达式；子集外构造
→ 拒绝闭合。记号规范化：ns（点路径前缀）/call/field/const/num/lit/name/op。
"""
import re
import zipfile

ZIP = 'D:/software/MDPro3/Data/script.zip'
KEYWORDS = {'function', 'local', 'if', 'then', 'else', 'elseif', 'end',
            'for', 'in', 'do', 'return', 'and', 'or', 'not'}
OPS = ('==', '~=', '<=', '>=', '..', '+', '-', '*', '/', '<', '>')
IDENT = re.compile(r'[A-Za-z_]\w*')
NUM = re.compile(r'\d+')


def lua_tokens(line):
    out, pos, member = [], 0, False
    while pos < len(line):
        if line.startswith('--', pos):
            break
        ch = line[pos]
        if ch in ' \t([{}]),;':
            pos += 1
            continue
        if ch in ':.':
            member = True
            pos += 1
            continue
        if any(line.startswith(o, pos) for o in OPS):
            op = max((o for o in OPS if line.startswith(o, pos)), key=len)
            out.append(('op', op))
            pos += len(op)
            member = False
            continue
        m = NUM.match(line, pos)
        if m:
            out.append(('num', m.group(0)))
            pos = m.end()
            continue
        m = IDENT.match(line, pos)
        if not m:
            pos += 1
            continue
        word, rest = m.group(0), line[m.end():].lstrip()
        if word in KEYWORDS:
            pos = m.end()
            continue
        if rest.startswith('.'):
            out.append(('ns', word))
            pos = m.end() + 1
            member = True
            continue
        if member:
            out.append(('call' if rest[:1] in ('(', '{') else 'field',
                        word))
        elif word in ('true', 'false', 'nil'):
            out.append(('lit', word))
        elif word.isupper():
            out.append(('const', word))
        else:
            out.append(('name', word))
        pos = m.end()
        member = False
    return out


def lua_file_functions(src, names):
    lines = src.splitlines()
    spans = {}
    for i, line in enumerate(lines):
        m = re.match(r'function ([\w.]+)\(', line)
        if m and m.group(1) in names:
            j = i + 1
            while j < len(lines) and lines[j] != 'end':
                j += 1
            spans[m.group(1)] = lines[i + 1:j]
    return spans


def lua_statement(line):
    stripped = line.strip()
    if not stripped or stripped.startswith('--') or stripped == 'end':
        return []
    if stripped.startswith('local '):
        return [('LocalAssign', lua_tokens(line), _lhs_names(line))]
    if re.match(r'^[\w.:!\[\]"\']+\s*=[^=]', stripped):
        return [('Assign', lua_tokens(line), _lhs_names(line))]
    if stripped.startswith(('if ', 'elseif ')):
        out = []
        head, _, tail = stripped.partition(' then ')
        tail = tail.strip()
        if tail.endswith('end'):
            tail = tail[:-3].strip()
        out.append(('IfStep', lua_tokens(head)))
        if tail:
            out.extend(lua_statement(tail))
        return out
    if stripped.startswith('for '):
        return [('ForInStep', lua_tokens(line))]
    if stripped.startswith('return'):
        return [('ReturnStep', lua_tokens(line))]
    if stripped.startswith(('while', 'repeat', 'goto')):
        return [('UNSUPPORTED', [stripped.split()[0]])]
    return [('CallStep', lua_tokens(line))]


def _lhs_names(line):
    lhs = line.split('=', 1)[0].replace('local', ' ')
    return [w for w in IDENT.findall(lhs) if w not in KEYWORDS]


def lua_inventory(src, names):
    out = {}
    for fn, lines in lua_file_functions(src, names).items():
        stmts = []
        for line in lines:
            stmts.extend(lua_statement(line))
        out[fn] = stmts
    return out


def read_zip_lua(path):
    with zipfile.ZipFile(ZIP) as z:
        return z.read(path).decode('utf-8')
