#!/usr/bin/env python3
"""在每个 framework/*.md 头部生成 ## 目录（锚点 = GitHub 风格小写连字符）。"""
import os, re

def slug(title):
    s = title.strip().lower()
    s = re.sub(r'[^\w一-鿿\- ]', '', s)  # 去标点（保留中文/字母/数字/连字符/空格）
    s = s.replace(' ', '-')
    return s

for fn in sorted(os.listdir('framework')):
    if not fn.endswith('.md') or fn == 'CHANGELOG.md':
        continue
    p = os.path.join('framework', fn)
    lines = open(p, encoding='utf-8').read().split('\n')
    # 若文件头 4 行之后已有旧 ## 目录 块，先移除，避免重复生成
    i = 4
    if i < len(lines) and lines[i] == '## 目录':
        j = i + 1
        while j < len(lines) and (lines[j].strip() == '' or re.match(r'^\s*- ', lines[j])):
            j += 1
        del lines[i:j]
    # 收集现有标题（跳过文件头 4 行）
    toc = ['## 目录', '']
    for ln in lines[4:]:
        m = re.match(r'^(#{2,6})\s+(.+)$', ln)
        if m:
            level = len(m.group(1))
            title = m.group(2).strip()
            indent = '  ' * (level - 2)
            toc.append(f'{indent}- [{title}](#{slug(title)})')
    if len(toc) == 2:   # 无标题，跳过
        continue
    # 插入到文件头 4 行之后
    new = lines[:4] + toc + [''] + lines[4:]
    open(p, 'w', encoding='utf-8').write('\n'.join(new))
    print(f'TOC added: {fn} ({len(toc)-2} entries)')
