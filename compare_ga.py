#!/usr/bin/env python3
"""对比随机变异 vs SYN导向变异的收敛速度"""
import sys, os, pickle, time, random, io
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from model.card import Card
from scoring.aggregator import score_deck

# 加载预解析卡片
with open('precomputed_cards_cards.pkl', 'rb') as f:
    all_cards = pickle.load(f)
print(f"加载 {len(all_cards)} 张卡")

card_list = list(all_cards.values())
main_pool = [c for c in card_list if not (c.monster_type and c.monster_type.name in ('FUSION','SYNCHRO','XYZ','LINK'))]
extra_pool = [c for c in card_list if c.monster_type and c.monster_type.name in ('FUSION','SYNCHRO','XYZ','LINK')]
print(f"主卡候选: {len(main_pool)}, 额外候选: {len(extra_pool)}")

FIXED_ID = 89631139  # 青眼白龙
fixed_card = all_cards.get(FIXED_ID)
if not fixed_card:
    print(f"固定卡 {FIXED_ID} 不存在!")
    sys.exit(1)
print(f"固定卡: {fixed_card.name}")

POP = 5
GEN = 5
ELITE = 1

# 预计算 ICP
icp_cache = {cid: getattr(c, 'icp', 5.0) for cid, c in all_cards.items()}

# 按 ICP 排序，取 top-N 作为候选池（模拟缩小搜索空间）
main_by_icp = sorted(main_pool, key=lambda c: icp_cache.get(c.id, 0), reverse=True)[:500]
extra_by_icp = sorted(extra_pool, key=lambda c: icp_cache.get(c.id, 0), reverse=True)[:200]


def random_init(main_pool, extra_pool, size_main, size_extra):
    main = [fixed_card]
    extra = []
    while len(main) < size_main:
        c = random.choice(main_pool)
        if main.count(c) < 3:
            main.append(c)
    while len(extra) < size_extra:
        c = random.choice(extra_pool)
        if extra.count(c) < 3:
            extra.append(c)
    return main, extra


def score_one(main, extra):
    result = score_deck(main + extra)
    cards_syn = {cr['card_id']: cr['D3_SYN'] for cr in result['cards']}
    return result['deck_total'], cards_syn


# ============ 随机变异 ============
def random_ga():
    pop = []
    for _ in range(POP):
        m, e = random_init(main_by_icp, extra_by_icp, 40, 15)
        s, syn_map = score_one(m, e)
        pop.append((m, e, s, syn_map))

    history = []
    for gen in range(GEN):
        t0 = time.time()
        scored = 0

        # 评分新个体
        for i, (m, e, s, syn) in enumerate(pop):
            if s is None:
                s, syn = score_one(m, e)
                pop[i] = (m, e, s, syn)
                scored += 1

        ranked = sorted(pop, key=lambda x: x[2], reverse=True)
        best_score = ranked[0][2]
        avg_score = sum(x[2] for x in pop) / len(pop)
        history.append((gen+1, avg_score, best_score, scored))
        print(f"  [随机] 代{gen+1:2d}: 均={avg_score:.1f} 优={best_score:.1f} 评分{scored}次 {time.time()-t0:.1f}s")

        # 收敛?
        if gen >= 8:
            recent = [h[2] for h in history[-5:]]
            if max(recent) - min(recent) < 0.5:
                print(f"  [随机] 收敛于第{gen+1}代")
                break

        # 精英保留
        new_pop = [(list(m), list(e), s, dict(syn)) for m, e, s, syn in ranked[:ELITE]]

        # 生成下一代
        while len(new_pop) < POP:
            # 锦标赛选择
            k = min(5, len(pop))
            p1 = max(random.sample(pop, k), key=lambda x: x[2])
            p2 = max(random.sample(pop, k), key=lambda x: x[2])

            # 交叉：合并可变卡池
            child_main = [fixed_card]
            child_extra = []
            seen = set()
            for c in p1[0][1:] + p2[0][1:]:
                if c.id not in seen:
                    seen.add(c.id)
                    child_main.append(c)
            for c in p1[1] + p2[1]:
                if len(child_extra) < 15 and all(x.id != c.id for x in child_extra):
                    child_extra.append(c)

            # 随机填充到满
            while len(child_main) < 40:
                c = random.choice(main_by_icp)
                if child_main.count(c) < 3:
                    child_main.append(c)
            while len(child_extra) < 15:
                c = random.choice(extra_by_icp)
                if child_extra.count(c) < 3:
                    child_extra.append(c)

            # 变异：随机替换 2 张
            if random.random() < 0.5:
                mutable = [c for c in child_main[1:]]  # 非固定
                if mutable:
                    for _ in range(2):
                        if mutable:
                            child_main.remove(random.choice(mutable))
                            c = random.choice(main_by_icp)
                            child_main.append(c)
                            mutable = [x for x in child_main[1:]]

            new_pop.append((child_main, child_extra, None, None))

        pop = new_pop

    return history


# ============ SYN 导向变异 ============
def guided_ga():
    pop = []
    for _ in range(POP):
        m, e = random_init(main_by_icp, extra_by_icp, 40, 15)
        s, syn_map = score_one(m, e)
        pop.append((m, e, s, syn_map))

    history = []
    for gen in range(GEN):
        t0 = time.time()
        scored = 0

        for i, (m, e, s, syn) in enumerate(pop):
            if s is None:
                s, syn = score_one(m, e)
                pop[i] = (m, e, s, syn)
                scored += 1

        ranked = sorted(pop, key=lambda x: x[2], reverse=True)
        best_score = ranked[0][2]
        avg_score = sum(x[2] for x in pop) / len(pop)
        history.append((gen+1, avg_score, best_score, scored))
        print(f"  [导向] 代{gen+1:2d}: 均={avg_score:.1f} 优={best_score:.1f} 评分{scored}次 {time.time()-t0:.1f}s")

        if gen >= 8:
            recent = [h[2] for h in history[-5:]]
            if max(recent) - min(recent) < 0.5:
                print(f"  [导向] 收敛于第{gen+1}代")
                break

        new_pop = [(list(m), list(e), s, dict(syn)) for m, e, s, syn in ranked[:ELITE]]

        while len(new_pop) < POP:
            k = min(5, len(pop))
            p1 = max(random.sample(pop, k), key=lambda x: x[2])
            p2 = max(random.sample(pop, k), key=lambda x: x[2])

            child_main = [fixed_card]
            child_extra = []
            seen = set()
            for c in p1[0][1:] + p2[0][1:]:
                if c.id not in seen:
                    seen.add(c.id)
                    child_main.append(c)
            for c in p1[1] + p2[1]:
                if len(child_extra) < 15 and all(x.id != c.id for x in child_extra):
                    child_extra.append(c)

            # ICP 加权填充
            while len(child_main) < 40:
                c = random.choice(main_by_icp[:1000])
                if child_main.count(c) < 3:
                    child_main.append(c)
            while len(child_extra) < 15:
                c = random.choice(extra_by_icp[:500])
                if child_extra.count(c) < 3:
                    child_extra.append(c)

            # SYN 导向变异
            if random.random() < 0.5:
                mutable = [c for c in child_main[1:]]
                if mutable:
                    # 用父代的 SYN 找最差卡
                    parent = p1 if p1[3] else p2
                    syn_map = parent[3] if parent[3] else {}
                    sorted_by_syn = sorted(mutable, key=lambda c: syn_map.get(c.id, 5.0))
                    for _ in range(min(2, len(sorted_by_syn))):
                        child_main.remove(sorted_by_syn[0])
                        candidate = random.choice(main_by_icp[:500])
                        child_main.append(candidate)
                        sorted_by_syn = [x for x in child_main[1:]]
                        sorted_by_syn.sort(key=lambda c: syn_map.get(c.id, 5.0))

            new_pop.append((child_main, child_extra, None, None))

        pop = new_pop

    return history


# ============ 运行对比 ============
print("\n" + "="*60)
print("随机变异")
print("="*60)
t0 = time.time()
random_hist = random_ga()
random_time = time.time() - t0

print(f"\n{'='*60}")
print("SYN导向变异")
print("="*60)
t0 = time.time()
guided_hist = guided_ga()
guided_time = time.time() - t0

# ============ 结果 ============
print(f"\n{'='*60}")
print("对比结果")
print(f"{'='*60}")
print(f"{'代':>4s} {'随机均':>8s} {'随机优':>8s} {'导向均':>8s} {'导向优':>8s}")
for i in range(max(len(random_hist), len(guided_hist))):
    rg = random_hist[i] if i < len(random_hist) else ('-', '-', '-')
    gg = guided_hist[i] if i < len(guided_hist) else ('-', '-', '-')
    r_avg = f"{rg[1]:.1f}" if isinstance(rg[1], float) else rg[1]
    r_best = f"{rg[2]:.1f}" if isinstance(rg[2], float) else rg[2]
    g_avg = f"{gg[1]:.1f}" if isinstance(gg[1], float) else gg[1]
    g_best = f"{gg[2]:.1f}" if isinstance(gg[2], float) else gg[2]
    print(f"{i+1:4d} {r_avg:>8s} {r_best:>8s} {g_avg:>8s} {g_best:>8s}")

print(f"\n随机总耗时: {random_time:.0f}s ({random_time/60:.1f}min), {len(random_hist)}代")
print(f"导向总耗时: {guided_time:.0f}s ({guided_time/60:.1f}min), {len(guided_hist)}代")
