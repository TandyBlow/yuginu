"""_slicer.py — 通用顶层块切片器 (打分重构用)。

parse_blocks: 按列0的 def/class/赋值 切顶层块, 吸收前置列0 @decorator 行。
write_package: 按配置把块逐字分到子模块, 生成 __init__.py, 删源文件。
等价性由 refactor_equiv.py 兜底。
"""
import os, re


def parse_blocks(text):
    lines = text.splitlines(keepends=True)
    # 预计算每行是否落在跨行三引号字符串内 (基于前序行三引号计数奇偶)。
    # 避免把 docstring 里的 "NAME =" / "NAME:" 文本误当顶层赋值。
    inside = []
    cnt = 0
    for ln in lines:
        inside.append(cnt % 2 == 1)
        cnt += ln.count('"""') + ln.count("'''")
    raw = []
    for i, ln in enumerate(lines):
        if inside[i]:
            continue
        m = re.match(r'def (\w+)\s*\(', ln)
        if m:
            raw.append((i, m.group(1)))
            continue
        m = re.match(r'class (\w+)\b', ln)
        if m:
            raw.append((i, m.group(1)))
            continue
        m = re.match(r'([A-Za-z_]\w*)\s*[:=]', ln)
        if m and not ln.startswith(('import ', 'from ')):
            raw.append((i, m.group(1)))
    # 吸收前置列0 @decorator 行到所属 def/class 块
    starts = []
    for i, name in raw:
        start = i
        while start - 1 >= 0 and lines[start - 1].startswith('@'):
            start -= 1
        starts.append((start, name))
    blocks = {}
    for idx, (start, name) in enumerate(starts):
        end = starts[idx + 1][0] if idx + 1 < len(starts) else len(lines)
        blocks[name] = ''.join(lines[start:end])
    return blocks


def write_package(src_path, pkg_dir, modules, base_imports, init_reexports,
                  init_side_effect_imports=(), header_doc='由切片脚本从源文件逐字切出'):
    """modules: {modname: (members, siblings)}. init_reexports: {modname: [names]}."""
    with open(src_path, encoding='utf-8') as f:
        text = f.read()
    blocks = parse_blocks(text)
    all_members = [m for members, _ in modules.values() for m in members]
    for m in all_members:
        if m not in blocks:
            raise SystemExit(f"FATAL: config 成员在源文件找不到: {m}")
    extra = [m for m in blocks if m not in all_members]
    if extra:
        raise SystemExit(f"FATAL: 源文件有未分配的顶层块: {extra}")

    os.makedirs(pkg_dir, exist_ok=True)
    for modname, (members, siblings) in modules.items():
        header = f'"""{modname} — {header_doc}"""\n\n'
        sib = ('\n'.join(siblings) + '\n\n') if siblings else ''
        body = '\n\n'.join(blocks[m].rstrip() + '\n' for m in members)
        content = header + base_imports + '\n' + sib + body
        with open(os.path.join(pkg_dir, modname + '.py'), 'w', encoding='utf-8') as f:
            f.write(content)
        nlines = content.count('\n') + (0 if content.endswith('\n') else 1)
        flag = '  <<< OVER 200' if nlines > 200 else ''
        print(f"  {modname}.py: {nlines} lines{flag}")

    init = [f'"""{os.path.basename(pkg_dir)} — 拆分包, 公开面保持不变。"""\n\n']
    for modname, names in init_reexports.items():
        if names:
            init.append(f'from .{modname} import {", ".join(names)}\n')
    for modname in init_side_effect_imports:
        init.append(f'from . import {modname}  # 触发注册副作用\n')
    with open(os.path.join(pkg_dir, '__init__.py'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(init) + '\n')
    n_reexport = sum(len(v) for v in init_reexports.values())
    print(f"  __init__.py: {n_reexport} re-exported names + {len(init_side_effect_imports)} side-effect modules")

    os.remove(src_path)
    print(f"DONE: removed {src_path}")
