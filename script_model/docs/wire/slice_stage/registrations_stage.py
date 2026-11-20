# -*- coding: utf-8 -*-
"""registrations_stage — 注册点切片的中性对账与负控制（比较阶段才读生产 V2）。

对账口径：逐效果比较注册点列表 `(via, target)`（顺序按源码行号）。
- 生产的 `e0` 这类「在公共库里注册、卡脚本里没有注册点」的效果，两侧都表现为
  空列表，视为一致；
- 一侧有、另一侧没有的非空列表才计差异。
"""
import copy


def normalize_via(via):
    """把一侧的 via 文本归到同一粗粒度词汇：卡本体 / Duel / 其它。

    生产 V2 的 `via` 只有 `c:RegisterEffect`、`Duel.RegisterEffect`、`other` 三档，
    比源码的接收者文本更粗；不归一就全是假差异。归一后仍然能看出「注册主体是不是
    卡本体」，而「具体是哪张卡注册的」这一信息在生产侧**本来就没有**——这是表示
    缺口，记录在报告里，不在对账里掩盖。
    """
    text = (via or '').strip()
    receiver = text.split(':RegisterEffect')[0] if ':RegisterEffect' in text         else text
    if receiver == 'c':
        return 'c:RegisterEffect'
    if text.startswith('Duel.RegisterEffect'):
        return 'Duel.RegisterEffect'
    return 'other'


def prod_registrations(doc_obj):
    out = {}
    for eff in doc_obj.get('effects') or []:
        rows = []
        for entry in eff.get('register') or []:
            target = entry.get('target') or {}
            rows.append((normalize_via(entry.get('via')),
                         target.get('id') or target.get('name') or
                         target.get('text') or ''))
        out[eff.get('node_id')] = rows
    return out


def _as_pairs(rows):
    """独立侧注册点：既接受 (via,target) 元组，也接受落盘的 {via,target,line} 字典。"""
    out = []
    for row in rows or []:
        if isinstance(row, dict):
            out.append((normalize_via(row.get('via')),
                        row.get('target') or ''))
        else:
            out.append((normalize_via(row[0]), row[1]))
    return out


def compare_script(path, mine, doc_obj):
    prod = prod_registrations(doc_obj)
    prod_effects = {(e.get('node_id')) for e in doc_obj.get('effects') or []}
    if doc_obj.get('kind') == 'lib' and not doc_obj.get('effects'):
        # 公共库脚本：生产侧根本不建效果记录（effects 为空），本片对库内注册点
        # 无法对账，记为 `library_effects_not_recorded`，不当作差异也不当作一致。
        return [{'path': path, 'effect': name, 'status':
                 'library_effects_not_recorded',
                 'independent': _as_pairs(rows), 'production': [],
                 'agrees': False}
                for name, rows in sorted(mine.items())]
    rows = []
    for name in sorted(set(mine) | set(prod)):
        left = _as_pairs(mine.get(name, []))
        right = [tuple(x) for x in prod.get(name, [])]
        if name not in prod_effects and name not in mine:
            status = 'empty_both'
        elif name not in prod_effects:
            status = 'effect_missing_in_production'
        elif not left and not right:
            status = 'empty_both'
        elif not right:
            status = 'registration_missing_in_production'
        elif not left:
            status = 'registration_missing_in_independent'
        else:
            status = 'compared'
        rows.append({'path': path, 'effect': name, 'status': status,
                     'independent': left, 'production': right,
                     'agrees': left == right})
    return rows


def summarize(rows):
    statuses = {}
    for row in rows:
        statuses[row['status']] = statuses.get(row['status'], 0) + 1
    registrations = sum(len(row['independent']) for row in rows)
    return {'statuses': dict(sorted(statuses.items())),
            'effects': len(rows),
            'registrations': registrations,
            'agrees': sum(1 for row in rows if row['agrees'])}


def classify(rows):
    """差异归类。单独分出「目标表达式未被表示」这一已知形态：

    生产的 `register.target` 只承载裸名字目标（`id`）；数字字面量、`e:GetHandler()`
    这类表达式目标一律为空。独立侧记录的是逐字表达式文本，因此这类差异说明的是
    **表示缺口**，不是两侧对注册事实的判断不同。
    """
    buckets = {}
    for row in rows:
        if row['agrees']:
            continue
        if row['status'] == 'compared':
            mine = row['independent']
            prod = row['production']
            if len(mine) == len(prod) and all(
                    a[0] == b[0] and b[1] == '' and a[1] != ''
                    for a, b in zip(mine, prod)):
                key = 'target_expression_not_represented'
            else:
                mine_via = ','.join(sorted(v for v, _ in mine))
                prod_via = ','.join(sorted(v for v, _ in prod))
                key = f'{mine_via}->{prod_via}'
        else:
            key = row['status']
        buckets[key] = buckets.get(key, 0) + 1
    return dict(sorted(buckets.items(), key=lambda kv: -kv[1]))


# ---- 负控制 ----

def negative_drop_registration(mine):
    mutated = copy.deepcopy(mine)
    for name, rows in mutated.items():
        if rows:
            before = list(rows)
            mutated[name] = rows[1:]
            return {'name': 'drop_registration', 'effect': name,
                    'before': before, 'after': list(mutated[name]),
                    'expected': 'registration_lists_differ',
                    'mutated': mutated}
    return {'name': 'drop_registration', 'expected': 'registration_lists_differ',
            'detected': False, 'reason': 'no_registration_in_fixture',
            'mutated': mine}


def negative_swap_target(mine):
    mutated = copy.deepcopy(mine)
    for name, rows in mutated.items():
        if rows:
            before = list(rows)
            via, target = _as_pairs(rows)[0]
            mutated[name] = [('invented:RegisterEffect', target)] + rows[1:]
            return {'name': 'swap_target', 'effect': name, 'before': before,
                    'after': list(mutated[name]),
                    'expected': 'registration_lists_differ',
                    'mutated': mutated}
    return {'name': 'swap_target', 'expected': 'registration_lists_differ',
            'detected': False, 'reason': 'no_registration_in_fixture',
            'mutated': mine}


def negative_invent_effect(mine):
    mutated = copy.deepcopy(mine)
    mutated['invented#9'] = [('c:RegisterEffect', 'c')]
    return {'name': 'invent_effect', 'effect': 'invented#9',
            'expected': 'effect_missing_in_production', 'mutated': mutated}


def run_negatives(path, mine, doc_obj):
    cases = {}
    for factory in (negative_drop_registration, negative_swap_target,
                    negative_invent_effect):
        case = factory(mine)
        rows = compare_script(path, case['mutated'], doc_obj)
        statuses = {row['status'] for row in rows}
        # 注入的「凭空效果」一定表现为生产侧缺该效果；其它注入靠状态或列表不一致。
        detected = bool(statuses & {'registration_missing_in_production',
                                    'effect_missing_in_production'}) or any(
            not row['agrees'] for row in rows
            if row['effect'] != 'invented#9')
        cases[case['name']] = {'effect': case.get('effect'),
                               'before': case.get('before'),
                               'after': case.get('after'),
                               'expected': case['expected'],
                               'detected': bool(detected) and
                                           case.get('detected', True) is not False,
                               'observed': summarize(rows)}
    return cases
