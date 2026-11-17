# -*- coding: utf-8 -*-
"""verify_render_coverage — 「可查看」不能漏代码：渲染件必须覆盖每条语句与函数头。

总目标要求每个脚本都能查看「完整翻译」。渲染器对未知语句类型有兜底（`<Kind>`），
所以真正要查的是两件事：

1. 渲染结果里**没有** `<Kind>` 这种占位符（出现了就是读不懂的翻译）；
2. 独立解析出来的**每条语句**与**每个函数头**的行号，都能在渲染结果的行号标记
   （`-- L<n>`）里找到对应。

行号取自独立解析器（`slice_stage.full_pool_content.load_view`），不读生产 V2，
所以这条检查不是渲染器自证。
"""
import collections
import json
import pathlib
import re
import sys

MARK = re.compile(r'-- L(\d+)')
PLACEHOLDER = re.compile(r'<\s*([A-Za-z_][\w]*)\s*>')
STATEMENT_KINDS = ('local', 'assign', 'call_stmt', 'return', 'if', 'while',
                   'for', 'repeat', 'do', 'break', 'function_def',
                   'local_function')


def _walk(node, out):
    if isinstance(node, list):
        for item in node:
            _walk(item, out)
        return
    if not isinstance(node, dict):
        return
    if node.get('kind') in STATEMENT_KINDS and isinstance(node.get('line'), int):
        out.append(node['line'])
    for key in ('body', 'branches', 'orelse'):
        value = node.get(key)
        if isinstance(value, (list, dict)):
            _walk(value, out)


def statement_lines(source):
    """源码里每条语句与每个函数头的起始行号（独立解析）。"""
    docs = pathlib.Path(__file__).resolve().parents[1] / 'docs/wire'
    if str(docs) not in sys.path:
        sys.path.insert(0, str(docs))
    from slice_stage import full_pool_content as fpc

    view = fpc.load_view(source)
    lines = []
    for name, fndef in (view.get('functions') or {}).items():
        if isinstance(fndef.get('line'), int):
            lines.append(fndef['line'])
        _walk(fndef.get('body'), lines)
    _walk(view.get('top'), lines)
    return sorted(set(lines))


def check_script(path, rendered):
    marks = {int(value) for value in MARK.findall(rendered)}
    placeholders = collections.Counter(PLACEHOLDER.findall(rendered))
    return marks, placeholders


def run(out_dir, zip_path='D:/software/MDPro3/Data/script.zip', limit=None,
        heartbeat=500):
    """逐脚本对账 → `render-coverage.json`（缺行清单 + 占位符统计）。"""
    import zipfile

    from script_model.wire import card_render, closure_v2

    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    archive = zipfile.ZipFile(zip_path)
    names = sorted(name for name in archive.namelist()
                   if name.startswith('script/') and name.endswith('.lua'))
    if limit:
        names = names[:limit]
    missing, placeholders = {}, collections.Counter()
    checked = 0
    try:
        for index, path in enumerate(names, 1):
            source = archive.read(path).decode('utf-8')
            doc = closure_v2.doc(path) or {}
            rendered = ''.join(
                card_render.function_text(name, fndef) + chr(10)
                for name, fndef in (doc.get('functions') or {}).items())
            # 文件级（函数外）语句同样要能查看
            if (doc.get('top_body') or {}).get('body'):
                rendered += card_render.block(doc['top_body'], 0)
            marks, found = check_script(path, rendered)
            placeholders.update(found)
            absent = [line for line in statement_lines(source)
                      if line not in marks]
            if absent:
                missing[path] = absent[:20]
            checked += 1
            if heartbeat and index % heartbeat == 0:
                print(f'progress {index}/{len(names)}', flush=True)
    finally:
        archive.close()
    payload = {'scripts': checked,
               'scripts_with_missing_lines': len(missing),
               'missing_lines_total': sum(len(items) for items in missing.values()),
               'missing': dict(sorted(missing.items())[:200]),
               'placeholders': dict(sorted(placeholders.items()))}
    (out / 'render-coverage.json').write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload
