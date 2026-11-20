# -*- coding: utf-8 -*-
"""script_verification — 把独立核验结果按义务写成逐脚本视图的一段。

只做呈现：状态来自 `full_pool_content.check_script`（受检字段见
`second-impl-scoped-evidence-v1.md`），覆盖数字来自 `source_obligations`。
没有交付记录时不产生任何结论。
"""
import json
import pathlib

from . import full_pool_content as fpc
from . import records_alias
from . import records_content
from . import source_obligations

STATUS_ZH = {
    'agrees': '受检字段一致',
    'endpoint_only': '未判（未声明实参）',
    'receiver_grounded_only': '未判（只有绑定依据）',
    'endpoint_not_in_contract': '未判（终点在合同外）',
    'rule_unchecked': '未判（规则未建模）',
    'effect_type_unchecked': '未判（类型无法归属）',
    'chain_located_rule_unchecked': '未判（链已定位）',
}


def load_records(delivery, path):
    target = pathlib.Path(delivery) / 'records' / \
        (path.split('/')[-1] + '.jsonl')
    if not target.is_file():
        return None
    return [json.loads(line) for line in
            target.read_text(encoding='utf-8').splitlines() if line]


def _zip_loader():
    """按固定 zip 读源码；只读取字节，不做任何提取。"""
    import zipfile

    archive = zipfile.ZipFile(fpc.ZIP_PATH)

    def load(name):
        try:
            return archive.read(name).decode('utf-8')
        except KeyError:
            return None

    return load, archive


def verification_lines(path, records, view, names=None, returns=None,
                       sources=None):
    names = names if names is not None else records_content.primitive_names()
    returns = returns if returns is not None else records_alias.primitive_returns()
    archive = None
    if sources is None:
        sources, archive = _zip_loader()
    try:
        rows = fpc.check_script(path, records, view, names, sources,
                                {}, returns)
    finally:
        if archive is not None:
            archive.close()
    counts = {}
    for row in rows:
        key = (row['obligation'], row['status'])
        counts[key] = counts.get(key, 0) + 1
    lines = ['| 义务 | 状态 | 条数 |', '|---|---|---|']
    for (obligation, status), count in sorted(counts.items()):
        lines.append(f'| {obligation} | {STATUS_ZH.get(status, status)} '
                     f'（`{status}`） | {count} |')
    agrees = sum(count for (_ob, status), count in counts.items()
                 if status == 'agrees')
    unjudged = sum(count for (_ob, status), count in counts.items()
                   if status in fpc.UNJUDGED_STATUSES)
    differs = len(rows) - agrees - unjudged
    sites = source_obligations.enumerate_sites(view)
    coverage = source_obligations.coverage(records, sites, names)
    gaps = [(family, entry['unrecorded_sites'])
            for family, entry in sorted(coverage.items())
            if entry['unrecorded_sites']]
    lines += ['', f'- 受检字段内一致：{agrees} 条；如实未判：{unjudged} 条；'
                  f'受检字段内不一致：{differs} 条。',
              '- 未判不等于一致：这些字段还需要裁定或更多源码证据。', '',
              '源码里存在、但交付没有对应记录的位点：', '']
    if gaps:
        lines += ['| 义务 | 未记录位点 |', '|---|---|']
        lines += [f'| {family} | {count} |' for family, count in gaps]
    else:
        lines.append('- 已枚举的族里没有未记录位点。')
    return lines


def acceptance_lines(record):
    """逐脚本验收判定 → 查看件的一段（数据来自 `slice_stage.acceptance`）。"""
    label = {'blocked': '未通过（有矛盾或缺记录）',
             'accepted_unverified': '未通过（无矛盾，但有字段核验不了）',
             'accepted_clean': '通过（按现行口径：受检字段无矛盾、无未判）'}
    lines = [f'- 判定：**{label.get(record["verdict"], record["verdict"])}**'
             f'（`{record["verdict"]}`）',
             f'- 记录 {record.get("records", 0)} 条：受检字段一致 '
             f'{record.get("agrees", 0)}、如实未判 {record.get("unjudged", 0)}']
    for item in record.get('blocked') or []:
        lines.append(f'- 缺口 `{item["code"]}`：{item.get("count")} 条'
                     + (f'（{item.get("reasons")}）' if item.get('reasons') else ''))
    for item in record.get('unverified') or []:
        lines.append(f'- 未判字段 `{item["code"]}`：{item.get("count")} 条'
                     f'——{item.get("note", "")}')
    for item in record.get('pending_rulings') or []:
        lines.append(f'- 待裁定：{item.get("count")} 条实例（{item.get("note")}）')
    return lines


def acceptance_record(acceptance_dir, path):
    target = pathlib.Path(acceptance_dir) / 'scripts.jsonl'
    if not target.is_file():
        return None
    with target.open(encoding='utf-8') as stream:
        for line in stream:
            if line.strip() and f'"{path}"' in line:
                import json as _json
                row = _json.loads(line)
                if row.get('path') == path:
                    return row
    return None


def acceptance_section(path, acceptance_dir):
    record = acceptance_record(acceptance_dir, path)
    if record is None:
        return ['', '## 9. 逐脚本验收判定', '',
                f'- `{acceptance_dir}/scripts.jsonl` 里没有这张卡，无法给出判定']
    return ['', '## 9. 逐脚本验收判定', ''] + acceptance_lines(record)


def section(path, delivery, source_text):
    records = load_records(delivery, path)
    if records is None:
        return ['', '## 8. 独立核验（受检字段）', '',
                f'- 交付目录里没有该脚本的记录文件：`{delivery}`']
    view = fpc.load_view(source_text)
    lines = verification_lines(path, records, view)
    return ['', '## 8. 独立核验（受检字段）', ''] + lines
