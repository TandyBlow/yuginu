# -*- coding: utf-8 -*-
"""card_view — 逐脚本查看件：原文、结构翻译、效果属性、义务账、保真、剩余缺口。

用途：满足「每张卡/每个公共库都能在一处看清翻译与缺口」的交付要求，同时是
人工抽审的入口。只做呈现：所有数字都来自冻结 zip / V2 库 / 冻结总账，
不在这里产生任何闭合判定。
"""
import json
import pathlib

from . import card_render, closure_fidelity, closure_fidelity_v2, closure_v2

PILOT = pathlib.Path(__file__).resolve().parents[1] / '_out/closure_pilot_p1'
_pilot_claims = {}

HEADER = ('| 维度 | 值 |\n|---|---|\n')
OBLIGATIONS = ('O-ACTION', 'O-REPR-STRUCT', 'O-DECL-ATTR', 'O-TRIGGER',
               'O-CONDITION', 'O-COST', 'O-TARGET', 'O-OPERATION', 'O-LIMIT',
               'O-DURATION', 'O-REG', 'O-DEP', 'O-IDENT', 'O-FIDELITY',
               'O-UNCLASSIFIED-GAP')


def source_lines(path):
    return closure_fidelity.read_zip_lua(path).splitlines()


def _fence(text, lang='lua'):
    return f'```{lang}\n{text}\n```'


def _attrs(effect):
    out = []
    for attr in effect.get('attrs') or []:
        args = ', '.join(card_render.expr(a) for a in attr.get('args') or [])
        out.append(f"{attr.get('set')}({args})")
    return out


def _effects(doc):
    lines = []
    for i, effect in enumerate(doc.get('effects') or []):
        regs = ', '.join(f"L{r.get('span')} {r.get('via')}"
                         for r in effect.get('register') or [])
        attrs = ' '.join(_attrs(effect))
        lines.append(f"- `/effects/{i}` id={effect.get('node_id')} "
                     f"origin={effect.get('origin')} 注册={regs or '未注册'}")
        if attrs:
            lines.append(f"  - 属性装配: {attrs}")
        handlers = effect.get('handlers') or {}
        for role, value in sorted(handlers.items()):
            lines.append(f'  - {role}: {card_render.expr(value)}')
    return lines or ['- （本脚本无效果记录）']


def pilot_claims(path):
    """试点闭合记录里该脚本的认领数（按义务）——试点范围外恒为空。"""
    if not _pilot_claims:
        records = PILOT / 'closure_records.jsonl'
        if records.is_file():
            for line in records.read_text(encoding='utf-8').splitlines():
                if not line:
                    continue
                record = json.loads(line)
                key = record['id'].split('#')[0]
                counts = _pilot_claims.setdefault(key, {})
                counts[record['obligation']] =                     counts.get(record['obligation'], 0) + 1
    return _pilot_claims.get(path, {})


def _obligation_table(rows, claims):
    counts = {}
    samples = {}
    for row in rows:
        for inst in row['translation']:
            key = (inst['obligation'], inst.get('status'), inst.get('gap_id'))
            counts[key] = counts.get(key, 0) + 1
            samples.setdefault(key, []).append(inst['id'])
    lines = ['| 义务 | 状态 | 缺口族 | 位点 | 试点认领 | 示例键 |',
             '|---|---|---|---|---|---|']
    for obligation in OBLIGATIONS:
        for (ob, status, gap), count in sorted(counts.items(),
                                               key=lambda kv: -kv[1]):
            if ob != obligation:
                continue
            example = samples[(ob, status, gap)][0]
            lines.append(f'| {ob} | {status} | {gap or "—"} | {count} | '
                         f'{claims.get(ob, 0)} | `{example}` |')
    return lines


def _dependencies(rows):
    lines, seen = [], set()
    for row in rows:
        for inst in row['translation']:
            if inst['obligation'] != 'O-DEP':
                continue
            key = inst['id']
            if key in seen:
                continue
            seen.add(key)
            callee = row.get('callee') or {}
            lines.append(f"- `{row['ptr']}` callee={callee.get('form')}/"
                         f"{callee.get('method')} L{row.get('span')} "
                         f"status={inst.get('status')} "
                         f"gap={inst.get('gap_id')}")
    return lines or ['- （本脚本无依赖义务位点）']


def fidelity_status(path):
    doc = closure_v2.doc(path)
    scope = sorted(doc.get('functions') or {})
    report = closure_fidelity_v2.report(closure_fidelity.read_zip_lua(path),
                                        doc, scope)
    if report is not None:
        return '通过', report
    return '未通过（冻结检查器拒收）', None


def render(path, rows, delivery=None, acceptance=None):
    doc = closure_v2.doc(path) or {}
    source = source_lines(path)
    numbered = '\n'.join(f'{i:>4} {text}'
                         for i, text in enumerate(source, 1))
    functions = doc.get('functions') or {}
    parts = [f'# {path}', '',
             '> 本件由冻结输入生成：原文＝`script.zip`（SHA `daeb8479…`）、'
             '结构＝`v2.sqlite3`、义务＝冻结总账。行尾 `-- L<n>` 是源行号。', '']
    parts.append(HEADER + f"| 源 SHA | `{doc.get('source', {}).get('sha256')}` |\n"
                 f"| V2 状态 | `{doc.get('status')}`（format "
                 f"{doc.get('format_version')}） |\n"
                 f"| 函数数 | {len(functions)} |\n"
                 f"| 效果数 | {len(doc.get('effects') or [])} |\n"
                 f"| 义务位点 | {sum(len(r['translation']) for r in rows)} |")
    parts += ['', '## 1. 原文（冻结 zip，逐行号）', '',
              _fence(numbered)]
    parts += ['', '## 2. 结构翻译（V2 → 可读 Lua 形）', '']
    for name in sorted(functions):
        parts += [_fence(card_render.function_text(name, functions[name]))]
        parts.append('')
    if (doc.get('top_body') or {}).get('body'):
        parts += ['顶层语句（文件级）', '',
                  _fence(card_render.block(doc['top_body'], 0))]
    parts += ['', '## 3. 效果与属性装配（被动效果也在其中）', '']
    parts += _effects(doc)
    claims = pilot_claims(path)
    parts += ['', '## 4. 义务账（冻结总账逐实例）', '',
              f'- 试点闭合认领（该脚本）：{sum(claims.values())} 条'
              '（试点只覆盖 8 张卡 + 4 个库函数域，范围外的 0 不代表未翻译）', '']
    parts += _obligation_table(rows, claims)
    parts += ['', '## 5. 依赖义务位点（O-DEP）', '']
    parts += _dependencies(rows)
    status, _report = fidelity_status(path)
    parts += ['', '## 6. 结构保真（冻结检查器结论）', '', f'- 结论：{status}',
              '- 说明：保真按「整脚本逐语句逐表达式对应」判定；未通过不等于'
              '内容错，需按差异类别归因（数值写法/顶层语句/子集外构造）。']
    open_keys = [inst['id'] for row in rows for inst in row['translation']
                 if inst['status'] in ('gap', 'unproven')]
    parts += ['', '## 7. 剩余缺口（总账仍记为开放的实例）', '',
              f'- 计数：{len(open_keys)}']
    parts += [f'- `{key}`' for key in open_keys[:10]]
    if len(open_keys) > 10:
        parts.append(f'- …另有 {len(open_keys) - 10} 条，见义务账与总账。')
    if delivery:
        from . import card_view_verification
        parts += card_view_verification.section(
            path, delivery, closure_fidelity.read_zip_lua(path),
            acceptance=acceptance)
    return '\n'.join(parts) + '\n'


def _groups(wanted=None):
    from . import closure_inputs
    current, rows = None, []
    with open(closure_inputs.resolve_ledger(), encoding='utf-8') as stream:
        for line in stream:
            path = line[:100].split('"path": "', 1)[1].split('"', 1)[0]
            if wanted is not None and path not in wanted:
                continue
            if path != current:
                if current is not None:
                    yield current, rows
                current, rows = path, []
            rows.append(json.loads(line))
    if current is not None:
        yield current, rows


def view_cards(out_dir, wanted=None, delivery=None, acceptance=None):
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for path, rows in _groups(wanted):
        closure_v2._cache.clear()
        text = render(path, rows, delivery=delivery, acceptance=acceptance)
        target = out / (path.replace('/', '__') + '.md')
        target.write_text(text, encoding='utf-8', newline='\n')
        written.append(target.name)
    return {'scripts': len(written), 'out': str(out)}
