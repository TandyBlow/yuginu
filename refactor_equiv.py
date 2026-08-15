#!/usr/bin/env python3
"""refactor_equiv.py — 打分代码重构的行为等价性回归基线 (安全网)

始终用 PYTHONHASHSEED=0 运行 (消除 str-set 跨进程迭代乱序):
  PYTHONHASHSEED=0 python refactor_equiv.py baseline   # 生成/覆盖 oracle 指纹
  PYTHONHASHSEED=0 python refactor_equiv.py check      # 比对 oracle; 零diff=PASS 退出0

原理:
  取固定多样化样本 (~120张, 覆盖怪/魔/陷/仪式/融合/同调/超量/连接/灵摆),
  每张新鲜加载 + segment_card, 复刻 score_card 前奏 (SUMMON_RULE 过滤),
  然后直接调用五维函数捕获【全精度】icp/acc/syn/mat/eff + roles。
  deckbuilding availability recompute 已内聚进 calculate_efficiency, 无需在此显式调用。
  重构前后指纹逐字段相同 = 零行为变更。
  全精度用 repr(float) 捕获, 比 score_card 的 round(.,1) 灵敏 10x。
"""
import sys, os, json, io, inspect
from collections import defaultdict

ROOT = os.path.dirname(os.path.abspath(__file__))
SCORER = os.path.join(ROOT, 'scorer')
sys.path.insert(0, SCORER)
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from database.card_db import CardDatabase, determine_monster_type, TYPE_MONSTER, TYPE_SPELL, TYPE_TRAP
from parser.text_parser import segment_card

from model.card import get_trigger_condition
from model.card import iter_effect_groups, iter_effect_groups_full, TriggerCondition, ROW_MAIN
from scoring.icp import calculate_icp
from scoring.acc import calculate_acc
from scoring.syn import calculate_syn, classify_roles_full
from scoring.mat import calculate_mat
from scoring.eff import calculate_efficiency
from probability_tables import ICP_SCALE_FACTOR

CDB = os.path.join(SCORER, 'cards.cdb')
STRINGS = os.path.join(ROOT, 'strings.conf')
ORACLE = os.path.join(ROOT, 'refactor_oracle', 'fingerprint.json')
SAMPLE_TARGET = 120
PER_BUCKET = 8

# 直接探针: 对目标模块的每个公开函数逐卡调用, 覆盖不经五维集成路径的函数。
# 按 inspect 参数名自动派发: card->卡, deck->样本, opponent_deck->样本。
PROBE_MODULES = [('scoring.isd_extensions', 'isd_extensions')]
SKIP_PROBES = {'apply_use_restriction_with_xyz_change_exemption'}  # 改写 card, 返回None, 无信号


def select_sample(db):
    """按 (card_type, monster_type) 分桶, 每桶取至多 PER_BUCKET 张 (按id升序), 确定性。"""
    ids = [r[0] for r in db.conn.execute("SELECT id FROM datas ORDER BY id")]
    buckets = defaultdict(list)
    for cid in ids:
        c = db.get_card(cid)
        if c is None:
            continue
        if not (c.ctype & (TYPE_MONSTER | TYPE_SPELL | TYPE_TRAP)):
            continue  # TYPE_TOKEN 等无三纲位，determine_card_type 抛错且不参与打分
        try:
            ctype = c.card_type_name
        except ValueError:
            ctype = 'OTHER'  # TYPE_TOKEN 等无 MONSTER/SPELL/TRAP 位，determine_card_type 抛错
        key = (ctype, determine_monster_type(c.ctype) or '-')
        if len(buckets[key]) < PER_BUCKET:
            buckets[key].append(cid)
    sample = []
    for k in sorted(buckets):
        sample.extend(buckets[k])
    return sorted(sample)[:SAMPLE_TARGET]


def score_one(card, deck, opponent):
    """复刻 aggregator.score_card 的前奏, 捕获五维全精度原值。card 必须是新鲜对象。"""
    # 移除 SUMMON_RULE 组原子（声明效果不进 ICP）。平铺行按 effect_id 过滤。
    _sr_ids = {full[0].effect_id for _, full, _ in iter_effect_groups_full(card, ROW_MAIN)
               if full and get_trigger_condition(full) == TriggerCondition.SUMMON_RULE}
    if _sr_ids:
        card.ceffects[ROW_MAIN] = [a for a in card.ceffects[ROW_MAIN] if a.effect_id not in _sr_ids]
    icp = calculate_icp(card, deck)
    acc = calculate_acc(card, deck)
    syn = calculate_syn(card, deck)
    mat = calculate_mat(card, opponent)
    icp_raw = icp / ICP_SCALE_FACTOR if icp is not None else 0.0
    eff = calculate_efficiency(card, icp_raw, deck)
    roles = sorted(classify_roles_full(card, deck))
    return {'icp': repr(icp), 'acc': repr(acc), 'syn': repr(syn),
            'mat': repr(mat), 'eff': repr(eff), 'roles': roles}


def _call_probe(fn, c, deck, opponent):
    """按参数名把 card/deck/opponent_deck 映射进函数; 不可派发或调用失败返回 sentinel。"""
    sig = inspect.signature(fn)
    kw = {}
    for p in sig.parameters.values():
        if p.name == 'card':
            kw['card'] = c
        elif p.name == 'deck':
            kw['deck'] = deck
        elif p.name == 'opponent_deck':
            kw['opponent_deck'] = opponent
        elif p.default is inspect.Parameter.empty:
            return None  # 有无法派发的必填参数, 跳过
    if 'card' not in kw:
        return None
    try:
        return repr(fn(**kw))
    except Exception as e:
        return f'ERR:{type(e).__name__}:{e}'


def run_probes(deck, opponent):
    """对每个 PROBE_MODULES 里模块的公开函数逐卡探针。必须在五维评分前跑(评分会改写card)。"""
    probes = {}
    for import_path, attr in PROBE_MODULES:
        mod = __import__(import_path, fromlist=[attr])
        funcs = [fn for name, fn in inspect.getmembers(mod, inspect.isfunction)
                 if (fn.__module__ == mod.__name__ or fn.__module__.startswith(mod.__name__ + '.'))
                 and not name.startswith('_')
                 and name not in SKIP_PROBES]
        for fn in funcs:
            bucket = {}
            for c in deck:
                v = _call_probe(fn, c, deck, opponent)
                if v is not None:
                    bucket[str(c.cid)] = v
            if bucket:
                probes[fn.__name__] = bucket
    return probes


def build(db):
    sample_ids = select_sample(db)
    deck = []
    for cid in sample_ids:
        c = db.get_card(cid)
        if c is None:
            continue
        c = segment_card(c)  # 纯函数：返回新 Card（含 ceffects）
        deck.append(c)
    opponent = None  # 无对手: MAT 返回None, 绕过 _calc_vul 的既存 a.value bug (mat.py:771)
    cards = {}
    for c in deck:
        cards[str(c.cid)] = {'name': c.cname, **score_one(c, deck, opponent)}
    probes = run_probes(deck, deck)  # 探针用样本池当 deck/opponent, 直接覆盖 isd_extensions 全函数
    return {'sample_count': len(deck), 'sample_ids': sample_ids,
            'cards': cards, 'probes': probes}


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'check'
    db = CardDatabase(CDB, STRINGS)
    fp = build(db)
    if mode == 'baseline':
        os.makedirs(os.path.dirname(ORACLE), exist_ok=True)
        with open(ORACLE, 'w', encoding='utf-8') as f:
            json.dump(fp, f, ensure_ascii=False, sort_keys=True, indent=1)
        print(f"BASELINE written: {ORACLE} ({fp['sample_count']} cards)")
        return
    with open(ORACLE, encoding='utf-8') as f:
        base = json.load(f)
    if fp['sample_ids'] != base['sample_ids']:
        only_old = set(base['sample_ids']) - set(fp['sample_ids'])
        only_new = set(fp['sample_ids']) - set(base['sample_ids'])
        print(f"FAIL: sample composition changed old-only={sorted(only_old)[:5]} new-only={sorted(only_new)[:5]}")
        sys.exit(2)
    diffs = []
    for cid, cur in fp['cards'].items():
        b = base['cards'].get(cid, {})
        for k in ('icp', 'acc', 'syn', 'mat', 'eff', 'roles'):
            if cur[k] != b.get(k):
                diffs.append(('dim', cid, cur['name'], k, b.get(k), cur[k]))
    base_probes = base.get('probes', {})
    for fname, bucket in fp['probes'].items():
        bb = base_probes.get(fname, {})
        for cid, v in bucket.items():
            if v != bb.get(cid):
                diffs.append(('probe', cid, fname, fname, bb.get(cid), v))
    for fname in base_probes:
        if fname not in fp['probes']:
            diffs.append(('probe_missing', '-', '-', fname, 'present', 'MISSING'))
    if diffs:
        print(f"FAIL: {len(diffs)} drift(s)")
        for kind, cid, name, k, old, new in diffs[:40]:
            print(f"  [{kind}] {cid} {name} {k}: {old} -> {new}")
        sys.exit(1)
    n_probes = sum(len(v) for v in fp['probes'].values())
    print(f"PASS: {fp['sample_count']} cards, {len(fp['probes'])} probe fns ({n_probes} calls), zero drift")


if __name__ == '__main__':
    main()
