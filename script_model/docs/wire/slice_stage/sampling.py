# -*- coding: utf-8 -*-
"""sampling — 人工分层抽审的抽样框、盲目清单与签署回执。

总目标要求「人工分层抽样 ≥1%（当前分母下 26,475 条）；代理自动复核不得冒充人工签署；
任何一条抽检出错误，该族整族重查」。

这个模块只做机制，不做判定：

- `frame()`：按（缺口组 × 义务 × 逐实例判定）分层，给出每层的总体数；
- `draw()`：用固定输入 SHA 派生的哈希排名抽层内样本，**可复现**（同输入必得同样本），
  总额 ≥ 总体的 1%，每层至少 1 条；
- `sheets()`：把样本写成复核清单（源码片段 + 记录原文 + 空白结论栏），
  **不写独立核验结论**，避免给复核人暗示；
- `signoff()`：读回填后的清单，校验必填字段与复核人身份，统计每层通过/错误，
  并在出现错误时把整族标成 `family_recheck_required`。

**边界**：本模块不产生、也不能产生「人工已抽样」的结论。清单没被真实复核人填写并签署
之前，`signoff` 不会给出任何通过率；把 `reviewer` 写成代理名字会被拒收。
"""
import collections
import hashlib
import json
import pathlib

TARGET_FRACTION = 0.01          # ≥1%
AGENT_NAMES = ('agent', 'pi', 'assistant', 'auto', 'gpt', 'claude', 'llm')


def _key(row):
    return (row.get('gap_id') or '?', row.get('obligation') or '?',
            row.get('verdict') or '?')


def frame(instances_path, wanted=None):
    """逐实例账本 → {层: 总体数} + 总量。"""
    counts = collections.Counter()
    total = 0
    with open(instances_path, encoding='utf-8') as stream:
        for line in stream:
            if not line.strip():
                continue
            row = json.loads(line)
            if wanted is not None and row['path'] not in wanted:
                continue
            counts[_key(row)] += 1
            total += 1
    return {'strata': {'|'.join(key): count
                       for key, count in sorted(counts.items())},
            'total': total}


def _hash_rank(seed, row):
    raw = '|'.join([seed, row['path'], row['ptr'], row.get('obligation') or ''])
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def draw(instances_path, out_path, seed, fraction=TARGET_FRACTION, wanted=None):
    """按层内哈希排名抽样 → 写 `sample.jsonl`，返回每层抽样数。

    同 (instances_path, seed, fraction) 必得同一批样本：排名只由内容哈希决定，
    不依赖遍历顺序。
    """
    population = frame(instances_path, wanted=wanted)
    quotas = {name: max(1, int(-(-count * fraction // 1)))
              for name, count in population['strata'].items()}
    picked = collections.defaultdict(list)
    out = pathlib.Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(instances_path, encoding='utf-8') as stream:
        for line in stream:
            if not line.strip():
                continue
            row = json.loads(line)
            if wanted is not None and row['path'] not in wanted:
                continue
            name = '|'.join(_key(row))
            picked[name].append((_hash_rank(seed, row), row))
    chosen = []
    for name, rows in picked.items():
        rows.sort(key=lambda item: item[0])
        chosen.extend(row for _rank, row in rows[:quotas[name]])
    chosen.sort(key=lambda row: _hash_rank(seed, row))
    with out.open('w', encoding='utf-8', newline='\n') as sink:
        for row in chosen:
            sink.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n')
    return {'population': population['total'],
            'sampled': len(chosen),
            'fraction': fraction,
            'seed': seed,
            'strata': {name: {'population': population['strata'][name],
                              'sampled': len([row for row in chosen
                                              if '|'.join(_key(row)) == name])}
                       for name in population['strata']}}


def _record_for(delivery, row):
    target = pathlib.Path(delivery) / 'records' / \
        (row['path'].split('/')[-1] + '.jsonl')
    if not target.is_file():
        return None
    key = f"{row['path']}#{row['ptr']}#{row['obligation']}"
    with target.open(encoding='utf-8') as stream:
        for line in stream:
            if not line.strip():
                continue
            record = json.loads(line)
            if record.get('id') == key:
                return record
    return None


def _statement_line(source, ptr):
    """指针 → 该节点在自己解析的 AST 里的行号（定位不到就 None）。

    用独立解析器（`slice_stage.full_pool_content.load_view`）而不是生产 V2 文档：
    复核人看的源码位置应当与独立核验同源。
    """
    from . import full_pool_content as fpc
    from . import records_repr

    parts = [token for token in (ptr or '').split('/') if token]
    if len(parts) < 5 or parts[0] != 'functions':
        return None
    view = fpc.load_view(source)
    for position in range(len(parts) - 1):
        if parts[position] == 'body' and parts[position + 1] == 'body':
            segments = parts[position + 3:]
            break
    else:
        return None
    statement = (view.get('statements') or {}).get((parts[1],
                                                    int(parts[position + 2])))
    if statement is None:
        return None
    try:
        node = (records_repr.resolve_path(statement, segments)
                if segments else statement)
    except (KeyError, IndexError, TypeError, ValueError):
        return None
    if not isinstance(node, dict):
        return None
    return node.get('line') or statement.get('line')


def _source_excerpt(source, ptr, context=6):
    """指针 → 源码片段（该语句前后若干行）；定位不了就返回 (None, None)。"""
    if not source:
        return None, None
    lines = source.splitlines()
    line = _statement_line(source, ptr)
    if line is None:
        return None, None
    start = max(1, line - context)
    end = min(len(lines), line + context)
    body = []
    for number in range(start, end + 1):
        marker = '   <== 目标行' if number == line else ''
        body.append(f'{number:>4} {lines[number - 1]}{marker}')
    return chr(10).join(body), line


def sheets(sample_path, delivery, out_path, zip_path, chunk=200):
    """抽样 → 复核清单（Markdown，多条一页，带空白结论栏）。"""
    import zipfile

    sample = [json.loads(line) for line in
              pathlib.Path(sample_path).read_text(encoding='utf-8').splitlines()
              if line.strip()]
    out = pathlib.Path(out_path)
    out.mkdir(parents=True, exist_ok=True)
    archive = zipfile.ZipFile(zip_path)
    written = []
    try:
        for start in range(0, len(sample), chunk):
            part = sample[start:start + chunk]
            answers = []
            lines = ['# 人工抽审清单（盲目：不含独立核验结论）', '',
                     f'- 条目：{len(part)}；本页为该批第 {start + 1}–{start + len(part)} 条',
                     '- 每条请填 `verdict`：`ok`（记录忠实）、`wrong`（记录与源码不符）、'
                     '`unclear`（看不清，需说明）',
                     '- `reviewer` 必须是真实复核人标识；代理自动复核不予受理', '']
            for index, row in enumerate(part, start + 1):
                record = _record_for(delivery, row)
                source = None
                try:
                    source = archive.read(row['path']).decode('utf-8')
                except KeyError:
                    source = None
                location = row['ptr']
                if record and not location.startswith('/functions/'):
                    payload = (record.get('representations') or [{}])[0].get(
                        'payload') or {}
                    location = ((payload.get('creation') or {}).get(
                        'call_ptr')) or location
                excerpt, line = _source_excerpt(source, location)
                lines += [f'## {index}. `{row["path"]}` `{row["ptr"]}` '
                          f'`{row["obligation"]}`', '',
                          f'- 账本状态：`{row.get("status")}`；缺口组：`{row.get("gap_id")}`',
                          f'- 该位点上的交付记录：{"有" if record else "没有"}']
                if source is not None and line:
                    lines += ['', '源码片段：', '', '```lua', excerpt, '```']
                if record:
                    lines += ['', '记录原文：', '', '```json',
                              json.dumps(record, ensure_ascii=False,
                                         sort_keys=True, indent=1), '```']
                lines += ['', '- `verdict`: ', '- `note`: ', '']
                answers.append({'key': f"{row['path']}#{row['ptr']}#"
                                       f"{row['obligation']}",
                                'verdict': '', 'note': '',
                                'reviewer': '', 'reviewed_at': ''})
            name = f'review-{start // chunk + 1:04d}'
            target = out / f'{name}.md'
            nl = chr(10)
            target.write_text(nl.join(lines) + nl, encoding='utf-8')
            # 与清单同名的回填模板：复核人填 verdict/note/reviewer/reviewed_at
            (out / f'{name}.answers.jsonl').write_text(
                nl.join(json.dumps(row, ensure_ascii=False)
                        for row in answers) + nl, encoding='utf-8')
            written.append(target.name)
    finally:
        archive.close()
    return {'sheets': len(written), 'entries': len(sample), 'out': str(out)}


def _is_agent(name):
    low = (name or '').strip().lower()
    return not low or any(token in low for token in AGENT_NAMES)


def signoff(sample_path, review_path, out_path, reviewer, reviewed_at,
            family_of=None):
    """回填清单 → 逐层统计 + 整族重查标记。代理签署一律拒收。"""
    if _is_agent(reviewer):
        raise ValueError('reviewer_must_be_human_identity')
    if not reviewed_at:
        raise ValueError('reviewed_at_required')
    sample = {}
    for line in pathlib.Path(sample_path).read_text(encoding='utf-8').splitlines():
        if line.strip():
            row = json.loads(line)
            sample[f"{row['path']}#{row['ptr']}#{row['obligation']}"] = row
    verdicts = {}
    for line in pathlib.Path(review_path).read_text(encoding='utf-8').splitlines():
        if line.strip():
            row = json.loads(line)
            verdicts[row['key']] = row
    missing = sorted(set(sample) - set(verdicts))
    unknown = sorted(set(verdicts) - set(sample))
    strata = collections.defaultdict(lambda: collections.Counter())
    errors = []
    for key, row in verdicts.items():
        origin = sample.get(key)
        if origin is None:
            continue
        name = '|'.join(_key(origin))
        strata[name]['reviewed'] += 1
        verdict = row.get('verdict')
        strata[name][verdict] += 1
        if verdict not in ('ok', 'wrong', 'unclear'):
            strata[name]['invalid'] += 1
        if verdict == 'wrong':
            errors.append({'key': key, 'family': (family_of or {}).get(key)
                           or origin.get('gap_id'), 'note': row.get('note')})
    recheck = sorted({item['family'] for item in errors if item['family']})
    payload = {'reviewer': reviewer, 'reviewed_at': reviewed_at,
               'sampled': len(sample), 'reviewed': len(verdicts),
               'missing': len(missing), 'unknown_keys': len(unknown),
               'strata': {name: dict(sorted(counts.items()))
                          for name, counts in sorted(strata.items())},
               'errors': errors,
               'family_recheck_required': recheck}
    pathlib.Path(out_path).write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding='utf-8')
    return payload
