#!/usr/bin/env python3
"""
genetic_search_guided.py — SYN 导向变异遗传算法（零额外 SYN 开销）

核心思路：score_deck() 内部已为每张卡计算 SYN，直接复用该结果指导变异，
不在变异阶段额外调用 calculate_syn/calculate_acc。

导向变异逻辑：
  1. 从上轮 score_deck 结果中读取每张卡的 SYN → 移除 SYN 最低的卡
  2. 替换卡从候选池中 ICP 加权随机采样（无 SYN 评估开销）
  3. 新卡组的 SYN 由下一轮 score_deck 自然计算
"""

import sys
import os
import pickle
import time
import random
import math
import io
from typing import Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from model.card import Card
from database.card_db import determine_monster_type


# ============================================================
# 配置
# ============================================================

class GAConfig:
    population_size: int = 100
    generations: int = 200
    elite_count: int = 10
    tournament_size: int = 5
    mutation_rate: float = 0.5        # 每个个体变异的概率
    replace_count: int = 2             # 每次变异替换几张卡
    candidate_pool_size: int = 80      # 每次变异评估多少候选卡

    # 导向权重：acc_weight + syn_weight + icp_weight = 1.0
    acc_weight: float = 0.35
    syn_weight: float = 0.45
    icp_weight: float = 0.20

    sampling_temperature: float = 0.4  # 采样温度（越低越贪心）

    def __init__(self, **kwargs):
        for k, v in kwargs.items():
            if hasattr(self, k):
                setattr(self, k, v)


# ============================================================
# score_deck 已为每张卡计算 SYN/ACC/ICP，直接复用，无需额外缓存
# ============================================================


# ============================================================
# 卡组个体
# ============================================================

class DeckIndividual:
    def __init__(self, main_cards: list[Card], extra_cards: list[Card],
                 fixed_main: set[int], fixed_extra: set[int]):
        self.main = list(main_cards)
        self.extra = list(extra_cards)
        self.fixed_main_ids = fixed_main
        self.fixed_extra_ids = fixed_extra
        self._score: Optional[float] = None
        self._detail: Optional[dict] = None

    @property
    def all_cards(self) -> list[Card]:
        return self.main + self.extra

    @property
    def score(self) -> Optional[float]:
        return self._score

    def set_score(self, s: float, detail: dict = None):
        self._score = s
        self._detail = detail
        # 从 detail 中提取每张卡的 SYN/ACC/ICP（来自 score_deck 的 cards 列表）
        self._card_syn: dict[int, float] = {}
        self._card_acc: dict[int, float] = {}
        self._card_icp: dict[int, float] = {}
        if detail and 'cards' in detail:
            for cr in detail['cards']:
                self._card_syn[cr['card_id']] = cr.get('D3_SYN', 5.0)
                self._card_acc[cr['card_id']] = cr.get('D2_ACC', 5.0)
                self._card_icp[cr['card_id']] = cr.get('D1_ICP', 5.0)

    def get_syn(self, card_id: int) -> float:
        """从上次评分结果获取某张卡的 SYN（免费）"""
        return getattr(self, '_card_syn', {}).get(card_id, 5.0)

    def mutable_main(self) -> list[Card]:
        return [c for c in self.main if c.cid not in self.fixed_main_ids]

    def mutable_extra(self) -> list[Card]:
        return [c for c in self.extra if c.cid not in self.fixed_extra_ids]

    def copy(self):
        new = DeckIndividual(list(self.main), list(self.extra),
                            self.fixed_main_ids, self.fixed_extra_ids)
        new._score = self._score
        new._detail = self._detail
        new._card_syn = dict(getattr(self, '_card_syn', {}))
        new._card_acc = dict(getattr(self, '_card_acc', {}))
        new._card_icp = dict(getattr(self, '_card_icp', {}))
        return new


# ============================================================
# 遗传算法
# ============================================================

class GuidedGA:
    def __init__(self, all_cards: dict[int, Card], fixed_main_ids: list[int],
                 fixed_extra_ids: list[int], main_size: int = 40, extra_size: int = 15,
                 config: GAConfig = None):
        self.all_cards = all_cards
        self.fixed_main_ids = set(fixed_main_ids)
        self.fixed_extra_ids = set(fixed_extra_ids)
        self.main_size = main_size
        self.extra_size = extra_size
        self.config = config or GAConfig()

        # 固定卡对象
        self.fixed_main_cards = [all_cards[cid] for cid in fixed_main_ids if cid in all_cards]
        self.fixed_extra_cards = [all_cards[cid] for cid in fixed_extra_ids if cid in all_cards]

        # 可自由填充的卡槽数
        self.free_main = main_size - len(self.fixed_main_cards)
        self.free_extra = extra_size - len(self.fixed_extra_cards)

        # 分类卡池
        self.main_pool = [c for c in all_cards.values()
                         if not self._is_extra_deck(c) and c.cid not in self.fixed_main_ids]
        self.extra_pool = [c for c in all_cards.values()
                          if self._is_extra_deck(c) and c.cid not in self.fixed_extra_ids]

        # ICP 预计算（已在上一步完成，这里只是读取作为采样权重）
        self._icp_cache: dict[int, float] = {}
        for cid, card in all_cards.items():
            self._icp_cache[cid] = getattr(card, 'icp', 5.0)

        self.population: list[DeckIndividual] = []
        self.generation_stats: list[dict] = []

    @staticmethod
    def _is_extra_deck(card: Card) -> bool:
        return determine_monster_type(card.ctype) in ('FUSION', 'SYNCHRO', 'XYZ', 'LINK')

    # ========== 初始化种群 ==========

    def initialize(self):
        print(f"初始化种群 ({self.config.population_size} 个体)...")
        for i in range(self.config.population_size):
            main = list(self.fixed_main_cards)
            extra = list(self.fixed_extra_cards)

            # ICP 加权随机采样填充主卡组
            while len(main) < self.main_size:
                card = self._weighted_sample(self.main_pool)
                if main.count(card) < 3:
                    main.append(card)

            # 额外卡组
            while len(extra) < self.extra_size:
                card = self._weighted_sample(self.extra_pool)
                if extra.count(card) < 3:
                    extra.append(card)

            self.population.append(DeckIndividual(
                main, extra, self.fixed_main_ids, self.fixed_extra_ids
            ))
        print(f"  完成")

    def _weighted_sample(self, pool: list[Card]) -> Card:
        """ICP 加权 + 温度采样"""
        t = self.config.sampling_temperature
        w = [max(0.01, self._icp_cache.get(c.cid, 5.0)) ** (1.0 / max(t, 0.01))
             for c in pool]
        total = sum(w)
        r = random.random() * total
        cum = 0
        for card, weight in zip(pool, w):
            cum += weight
            if r <= cum:
                return card
        return pool[-1]

    # ========== 选择 ==========

    def _tournament_select(self) -> DeckIndividual:
        k = min(self.config.tournament_size, len(self.population))
        candidates = random.sample(self.population, k)
        return max(candidates, key=lambda ind: ind.score or 0)

    # ========== SYN 导向变异（零额外开销）==========
    # 从 score_deck 结果读取已有 SYN，不在变异阶段调用 calculate_syn

    def _mutate(self, individual: DeckIndividual) -> DeckIndividual:
        """SYN 导向变异：用上次评分的 SYN 找弱卡，ICP 加权选替换卡"""
        mutated = individual.copy()
        mutated._score = None
        mutated._detail = None

        if self.free_main > 0 and random.random() < self.config.mutation_rate:
            self._mutate_section(mutated, is_main=True)
        if self.free_extra > 0 and random.random() < self.config.mutation_rate:
            self._mutate_section(mutated, is_main=False)

        return mutated

    def _mutate_section(self, individual: DeckIndividual, is_main: bool):
        if is_main:
            fixed_ids = self.fixed_main_ids
            pool = self.main_pool
            section = individual.main
        else:
            fixed_ids = self.fixed_extra_ids
            pool = self.extra_pool
            section = individual.extra

        mutable = [c for c in section if c.cid not in fixed_ids]
        if not mutable:
            return

        # Step 1: 从 score_deck 结果读取 SYN（免费！），找最差的卡移除
        sorted_by_syn = sorted(mutable, key=lambda c: individual.get_syn(c.cid))
        num_replace = min(self.config.replace_count, len(sorted_by_syn))
        cards_to_remove = random.sample(
            sorted_by_syn[:max(num_replace, len(sorted_by_syn) // 3)],
            min(num_replace, len(sorted_by_syn))
        )

        # Step 2: 移除
        for c in cards_to_remove:
            section.remove(c)

        # Step 3: ICP 加权采样选替换卡（无 SYN 评估开销）
        for _ in range(len(cards_to_remove)):
            candidates = random.sample(pool, min(self.config.candidate_pool_size, len(pool)))
            # 过滤同名卡超过 3 张的
            valid = [c for c in candidates
                    if sum(1 for x in individual.all_cards if x.cid == c.cid) < 3]
            if not valid:
                card = random.choice(pool)
            else:
                card = self._weighted_sample(valid)
            section.append(card)

    # ========== 交叉 ==========

    def _crossover(self, p1: DeckIndividual, p2: DeckIndividual) -> DeckIndividual:
        """两个父代合并可变卡池，用导向评分挑选填满子代"""
        child_main = list(self.fixed_main_cards)
        child_extra = list(self.fixed_extra_cards)

        # 合并可变卡基因池
        seen = set()
        gene_main = []
        for c in p1.mutable_main() + p2.mutable_main():
            if c.cid not in seen:
                seen.add(c.cid)
                gene_main.append(c)
        seen = set()
        gene_extra = []
        for c in p1.mutable_extra() + p2.mutable_extra():
            if c.cid not in seen:
                seen.add(c.cid)
                gene_extra.append(c)

        # 导向填充
        self._fill_guided(child_main, gene_main, self.main_size - len(child_main),
                         self.main_pool, is_main=True)
        self._fill_guided(child_extra, gene_extra, self.extra_size - len(child_extra),
                         self.extra_pool, is_main=False)

        return DeckIndividual(child_main, child_extra,
                             self.fixed_main_ids, self.fixed_extra_ids)

    def _fill_guided(self, deck: list[Card], gene_pool: list[Card],
                     slots: int, fallback_pool: list[Card], is_main: bool):
        """从基因池 ICP 加权采样填充（无 SYN 评估开销）"""
        existing = list(deck)

        for _ in range(slots):
            pool = gene_pool if gene_pool else fallback_pool
            valid = [c for c in pool
                    if sum(1 for x in existing if x.cid == c.cid) < 3]
            if not valid:
                card = random.choice(fallback_pool)
            else:
                card = self._weighted_sample(valid)
            deck.append(card)
            existing.append(card)
            if card in gene_pool:
                gene_pool.remove(card)

    # ========== 评分 ==========

    def _score_all(self):
        """用完整评分器给整副卡组打分（保留每张卡的 SYN/ACC/ICP 供变异使用）"""
        from scoring.aggregator import score_deck

        for i, ind in enumerate(self.population):
            if ind.score is not None:
                continue

            try:
                result = score_deck(ind.all_cards)
                ind.set_score(result['deck_total'], {
                    'avg_icp': result['avg_D1'],
                    'avg_acc': result['avg_D2'],
                    'avg_syn': result['avg_D3'],
                    'avg_eff': result['avg_D5'],
                    'cards': result['cards'],  # 每张卡的 D1~D5，供变异读 SYN
                })
            except Exception as e:
                ind.set_score(0.0)

            if (i + 1) % 50 == 0:
                print(f"  评分: {i+1}/{len(self.population)}")

    # ========== 主循环 ==========

    def run(self):
        print(f"\n{'='*60}")
        print(f"ACC+SYN导向遗传算法 (使用真实评分函数)")
        print(f"{'='*60}")
        print(f"  固定主卡: {len(self.fixed_main_cards)}张")
        print(f"  固定额外: {len(self.fixed_extra_cards)}张")
        print(f"  需填充主卡: {self.free_main}张, 额外: {self.free_extra}张")
        print(f"  主卡候选: {len(self.main_pool)}张, 额外候选: {len(self.extra_pool)}张")
        print(f"  种群: {self.config.population_size}, 代数: {self.config.generations}")
        print(f"  导向权重: ACC={self.config.acc_weight} "
              f"SYN={self.config.syn_weight} ICP={self.config.icp_weight}")

        if not self.population:
            self.initialize()

        for gen in range(self.config.generations):
            t0 = time.time()

            # 1. 评分
            print(f"\n--- 第 {gen+1}/{self.config.generations} 代 ---")
            self._score_all()

            # 2. 统计
            scores = [ind.score for ind in self.population if ind.score is not None and ind.score > 0]
            if not scores:
                print("  错误: 无有效评分")
                break
            avg = sum(scores) / len(scores)
            best = max(scores)

            best_ind = max(self.population,
                          key=lambda ind: ind.score if ind.score and ind.score > 0 else 0)
            detail = best_ind._detail or {}
            stat = {'gen': gen+1, 'avg': round(avg,1), 'best': round(best,1),
                    'icp': round(detail.get('avg_icp', 0), 1),
                    'acc': round(detail.get('avg_acc', 0), 1),
                    'syn': round(detail.get('avg_syn', 0), 1)}
            self.generation_stats.append(stat)
            print(f"  平均={avg:.1f} 最优={best:.1f} "
                  f"(ICP={stat['icp']} ACC={stat['acc']} SYN={stat['syn']})")

            # 收敛检测
            if gen >= 15:
                recent = [s['best'] for s in self.generation_stats[-10:]]
                if max(recent) - min(recent) < 0.3:
                    print(f"  收敛 (近10代最优变化<0.3)")
                    break

            # 3. 精英保留
            ranked = sorted(self.population,
                           key=lambda ind: ind.score if ind.score and ind.score > 0 else 0,
                           reverse=True)
            new_pop = [ranked[i].copy() for i in range(self.config.elite_count)]

            # 4. 生成下一代
            while len(new_pop) < self.config.population_size:
                if random.random() < 0.6:
                    p1 = self._tournament_select()
                    p2 = self._tournament_select()
                    child = self._crossover(p1, p2)
                else:
                    child = self._tournament_select().copy()
                child = self._mutate(child)
                new_pop.append(child)

            self.population = new_pop[:self.config.population_size]
            print(f"  耗时: {time.time()-t0:.1f}s")

        # 终轮评分
        print(f"\n最终评分...")
        self._score_all()
        best = max(self.population,
                  key=lambda ind: ind.score if ind.score and ind.score > 0 else 0)
        return best

    def print_result(self, best: DeckIndividual):
        print(f"\n{'='*60}")
        print(f"最优卡组  总分: {best.score:.1f}")
        print(f"{'='*60}")
        if best._detail:
            d = best._detail
            print(f"  ICP={d['avg_icp']} ACC={d['avg_acc']} "
                  f"SYN={d['avg_syn']} EFF={d['avg_eff']}")

        print(f"\n主卡组 ({len(best.main)}张):")
        for c in best.main:
            marker = " [固定]" if c.cid in self.fixed_main_ids else ""
            copies = best.main.count(c)
            print(f"  {c.cname} ×{copies}{marker}")

        print(f"\n额外卡组 ({len(best.extra)}张):")
        for c in best.extra:
            marker = " [固定]" if c.cid in self.fixed_extra_ids else ""
            print(f"  {c.cname}{marker}")

        print(f"\n进化曲线:")
        for s in self.generation_stats:
            print(f"  代{s['gen']:3d}: 均={s['avg']:5.1f} 优={s['best']:5.1f} "
                  f"ICP={s['icp']:.1f} ACC={s['acc']:.1f} SYN={s['syn']:.1f}")


# ============================================================
# CLI
# ============================================================

def main():
    import argparse
    p = argparse.ArgumentParser(description="ACC+SYN导向遗传算法 (真实评分函数)")
    p.add_argument("--fixed", type=int, action="append", default=[],
                   help="固定主卡组 card_id")
    p.add_argument("--fixed-extra", type=int, action="append", default=[],
                   help="固定额外卡组 card_id")
    p.add_argument("--main-size", type=int, default=40)
    p.add_argument("--extra-size", type=int, default=15)
    p.add_argument("--population", type=int, default=100)
    p.add_argument("--generations", type=int, default=200)
    p.add_argument("--elite", type=int, default=10)
    p.add_argument("--mutation-rate", type=float, default=0.5)
    p.add_argument("--replace-count", type=int, default=2,
                   help="每次变异替换几张卡")
    p.add_argument("--candidate-pool", type=int, default=80,
                   help="变异时评估多少候选卡")
    p.add_argument("--acc-weight", type=float, default=0.35)
    p.add_argument("--syn-weight", type=float, default=0.45)
    p.add_argument("--icp-weight", type=float, default=0.20)
    p.add_argument("--temperature", type=float, default=0.4)
    p.add_argument("--main-pool-limit", type=int, default=0,
                   help="主卡候选池上限（0=全池）")
    p.add_argument("--extra-pool-limit", type=int, default=0,
                   help="额外候选池上限（0=全池）")
    args = p.parse_args()

    # 加载预解析卡片
    base = os.path.dirname(__file__)
    cards_path = os.path.join(base, 'precomputed_cards_cards.pkl')
    print(f"加载预解析卡片: {cards_path}")
    t0 = time.time()
    with open(cards_path, 'rb') as f:
        all_cards: dict[int, Card] = pickle.load(f)
    print(f"  加载 {len(all_cards)} 张卡 ({time.time()-t0:.1f}s)")

    if not args.fixed:
        print("错误: 需要 --fixed CARD_ID（可多次指定）")
        return

    # 限制候选池（可选）
    config = GAConfig(
        population_size=args.population,
        generations=args.generations,
        elite_count=args.elite,
        mutation_rate=args.mutation_rate,
        replace_count=args.replace_count,
        candidate_pool_size=args.candidate_pool,
        acc_weight=args.acc_weight,
        syn_weight=args.syn_weight,
        icp_weight=args.icp_weight,
        sampling_temperature=args.temperature,
    )

    ga = GuidedGA(
        all_cards=all_cards,
        fixed_main_ids=args.fixed,
        fixed_extra_ids=args.fixed_extra,
        main_size=args.main_size,
        extra_size=args.extra_size,
        config=config,
    )

    # 如果指定了候选池上限
    if args.main_pool_limit > 0:
        ga.main_pool = sorted(ga.main_pool,
                             key=lambda c: ga._icp_cache.get(c.cid, 0), reverse=True)
        ga.main_pool = ga.main_pool[:args.main_pool_limit]
        print(f"主卡候选池缩减至: {len(ga.main_pool)}")
    if args.extra_pool_limit > 0:
        ga.extra_pool = sorted(ga.extra_pool,
                              key=lambda c: ga._icp_cache.get(c.cid, 0), reverse=True)
        ga.extra_pool = ga.extra_pool[:args.extra_pool_limit]
        print(f"额外候选池缩减至: {len(ga.extra_pool)}")

    best = ga.run()
    ga.print_result(best)

    # 保存 YDK
    ydk = os.path.join(base, 'best_deck.ydk')
    with open(ydk, 'w', encoding='utf-8') as f:
        f.write("#created by genetic_search_guided.py\n#main\n")
        for c in best.main:
            f.write(f"{c.cid}\n")
        f.write("#extra\n")
        for c in best.extra:
            f.write(f"{c.cid}\n")
        f.write("!side\n")
    print(f"\n卡组已保存: {ydk}")


if __name__ == '__main__':
    main()
