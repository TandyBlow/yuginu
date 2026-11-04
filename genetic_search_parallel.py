#!/usr/bin/env python3
"""
genetic_search_parallel.py — v2 修复版

修复:
  1. [BUG] 变异阶段 calculate_syn/calculate_acc 未导入 → 改用轻量启发式评估
  2. [BUG] 变异/交叉只用固定卡做上下文 → 改为完整卡组
  3. [PERF] 变异用两阶段筛选: ICP+Trait(粗筛) + 角色多样性(精选)
  4. [CONV] 最少30代 + 15代波动<1.0 才收敛(旧版8代0.3)
"""

import sys, os, pickle, time, random, io
from typing import Optional
from multiprocessing import Pool, cpu_count
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scorer'))
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

from model.card import Card, ROW_MAIN, ROW_PENDULUM, iter_effect_groups_full, get_trigger_condition
from database.card_db import determine_monster_type

# ============================================================
# Worker functions (module-level for Pool)
# ============================================================
_worker_cards = {}

def _init_worker(cards_pkl_path):
    global _worker_cards
    with open(cards_pkl_path, 'rb') as f:
        _worker_cards = pickle.load(f)

def _score_one_deck(card_ids):
    global _worker_cards
    from scoring.aggregator import score_deck
    try:
        deck = [_worker_cards[cid] for cid in card_ids if cid in _worker_cards]
        result = score_deck(deck)
        card_details = [{'card_id': cr['card_id'], 'D1_ICP': cr['D1_ICP'],
                         'D2_ACC': cr['D2_ACC'], 'D3_SYN': cr['D3_SYN']}
                        for cr in result['cards']]
        return {'score': result['deck_total'], 'avg_icp': result['avg_D1'],
                'avg_acc': result['avg_D2'], 'avg_syn': result['avg_D3'],
                'avg_eff': result['avg_D5'],
                'avg_coh': result.get('avg_D6', 10.0),
                'coh_mult': result.get('coherence_multiplier', 1.0),
                'cards': card_details}
    except Exception:
        # 评分崩溃不再静默——打印完整堆栈后仍按最差个体处理（保持选择行为），
        # 但让异常在 GA 日志中可见，避免带 bug 的卡系被无声淘汰。
        print(f"[GA] 评分崩溃 card_ids={card_ids[:5]}...", file=sys.stderr)
        traceback.print_exc()
        return {'score': 0, 'avg_icp': 0, 'avg_acc': 0, 'avg_syn': 0, 'avg_eff': 0, 'cards': []}

# ============================================================
# Config
# ============================================================
class GAConfig:
    population_size = 100
    generations = 200
    elite_count = 10
    tournament_size = 5
    mutation_rate = 0.6
    replace_count = 2
    candidate_pool_size = 80
    sampling_temperature = 0.4
    num_workers = 0

    # Convergence
    min_generations = 30
    convergence_window = 15
    convergence_threshold = 1.0

    # Heuristic weights for mutation (TI/TO-based, not label-based)
    eval_icp_weight = 0.15
    eval_ti_to_weight = 0.55   # 效果原子匹配（替代 trait_bonus）
    eval_role_weight = 0.30

    def __init__(self, **kwargs):
        for k, v in kwargs.items():
            if hasattr(self, k):
                setattr(self, k, v)
        if self.num_workers <= 0:
            self.num_workers = max(1, cpu_count() - 1)

# ============================================================
# Deck Individual
# ============================================================
class DeckIndividual:
    def __init__(self, main_cards, extra_cards, fixed_main, fixed_extra):
        self.main = list(main_cards)
        self.extra = list(extra_cards)
        self.fixed_main_ids = fixed_main
        self.fixed_extra_ids = fixed_extra
        self._score = None
        self._detail = None

    @property
    def all_cards(self):
        return self.main + self.extra

    @property
    def score(self):
        return self._score

    def set_score(self, s, detail=None):
        self._score = s
        self._detail = detail
        self._card_syn = {}
        self._card_acc = {}
        self._card_icp = {}
        if detail and 'cards' in detail:
            for cr in detail['cards']:
                self._card_syn[cr['card_id']] = cr.get('D3_SYN', 5.0)
                self._card_acc[cr['card_id']] = cr.get('D2_ACC', 5.0)
                self._card_icp[cr['card_id']] = cr.get('D1_ICP', 5.0)

    def get_syn(self, card_id):
        return getattr(self, '_card_syn', {}).get(card_id, 5.0)

    def compute_role_distribution(self):
        cached = getattr(self, '_role_dist', None)
        if cached is not None:
            return cached
        from scoring.syn import classify_roles_full
        role_dist = {}
        for c in self.all_cards:
            try:
                for r in classify_roles_full(c, []):
                    role_dist[r] = role_dist.get(r, 0) + 1
            except Exception:
                pass
        self._role_dist = role_dist
        return role_dist

    def mutable_main(self):
        return [c for c in self.main if c.cid not in self.fixed_main_ids]

    def mutable_extra(self):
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
# GA Engine
# ============================================================
class GuidedGAParallel:
    def __init__(self, all_cards, cards_pkl_path,
                 fixed_main_ids, fixed_extra_ids,
                 main_size=40, extra_size=15, config=None):
        self.all_cards = all_cards
        self.cards_pkl_path = cards_pkl_path
        self.fixed_main_ids = set(fixed_main_ids)
        self.fixed_extra_ids = set(fixed_extra_ids)
        self.main_size = main_size
        self.extra_size = extra_size
        self.config = config or GAConfig()

        self.fixed_main_cards = [all_cards[cid] for cid in fixed_main_ids if cid in all_cards]
        self.fixed_extra_cards = [all_cards[cid] for cid in fixed_extra_ids if cid in all_cards]
        self.free_main = main_size - len(self.fixed_main_cards)
        self.free_extra = extra_size - len(self.fixed_extra_cards)

        self.main_pool = [c for c in all_cards.values()
                         if not self._is_extra_deck(c) and c.cid not in self.fixed_main_ids]
        self.extra_pool = [c for c in all_cards.values()
                          if self._is_extra_deck(c) and c.cid not in self.fixed_extra_ids]

        self._card_max_copies = {}
        self._icp_cache = {cid: getattr(card, 'icp', 5.0) for cid, card in all_cards.items()}
        self._role_cache = {}

        self.population = []
        self.generation_stats = []
        self._pool = None  # 惰性建一次复用，避免每代重建+全池pkl重载

    @staticmethod
    def _is_extra_deck(card):
        return determine_monster_type(card.ctype) in ('FUSION', 'SYNCHRO', 'XYZ', 'LINK')

    def _max_copies(self, card):
        return self._card_max_copies.get(card.cid, 3)

    def set_pool(self, main_pool, extra_pool, card_max_copies=None):
        self.main_pool = main_pool
        self.extra_pool = extra_pool
        if card_max_copies:
            self._card_max_copies = card_max_copies

    # ===== Init =====
    def initialize(self):
        print(f"初始化种群 ({self.config.population_size} 个体)...")
        for _ in range(self.config.population_size):
            main = list(self.fixed_main_cards)
            extra = list(self.fixed_extra_cards)
            while len(main) < self.main_size:
                c = self._weighted_sample(self.main_pool)
                if main.count(c) < self._max_copies(c):
                    main.append(c)
            while len(extra) < self.extra_size:
                c = self._weighted_sample(self.extra_pool)
                if extra.count(c) < self._max_copies(c):
                    extra.append(c)
            self.population.append(DeckIndividual(main, extra, self.fixed_main_ids, self.fixed_extra_ids))
        print("  完成")

    def _weighted_sample(self, pool):
        t = max(self.config.sampling_temperature, 0.01)
        w = [max(0.01, self._icp_cache.get(c.cid, 5.0)) ** (1.0 / t) for c in pool]
        total = sum(w)
        r = random.random() * total
        cum = 0
        for card, weight in zip(pool, w):
            cum += weight
            if r <= cum:
                return card
        return pool[-1]

    def _tournament_select(self):
        k = min(self.config.tournament_size, len(self.population))
        candidates = random.sample(self.population, k)
        return max(candidates, key=lambda ind: ind.score or 0)

    # ===== Heuristic evaluation (for mutation) =====
    # 预计算卡组的效果原子和触发条件 profile（缓存，每代重建）
    _deck_atom_profile = None
    _deck_trigger_profile = None

    def _build_deck_profiles(self, deck_context):
        """构建卡组的原子类型集合和触发条件集合（用于快速TI/TO估计）"""
        atom_types = set()
        trigger_conditions = set()
        for c in deck_context:
            for row_idx in (ROW_MAIN, ROW_PENDULUM):
                for _, full, action in iter_effect_groups_full(c, row_idx):
                    for a in action:
                        if a.type:
                            atom_types.add(a.type)
                    tc = get_trigger_condition(full)
                    if tc is not None and tc.name != 'UNKNOWN':
                        trigger_conditions.add(tc.name)
        return atom_types, trigger_conditions

    def _eval_ti_to_estimate(self, candidate, deck_context):
        """
        快速 TI/TO 估计：候选卡的原子类型 vs 卡组的触发条件，反之亦然。
        不依赖字段/属性/种族标签，只看效果层面的互动可能。
        返回 0~10。
        """
        atom_prof, trig_prof = self._build_deck_profiles(deck_context)

        # 候选卡的原子类型
        cand_atoms = set()
        cand_triggers = set()
        for row_idx in (ROW_MAIN, ROW_PENDULUM):
            for _, full, action in iter_effect_groups_full(candidate, row_idx):
                for a in action:
                    if a.type:
                        cand_atoms.add(a.type)
                tc = get_trigger_condition(full)
                if tc is not None and tc.name != 'UNKNOWN':
                    cand_triggers.add(tc.name)

        # TI: 候选卡产生的事件能否触发卡组中卡的效果？
        # 简化：检查原子类型→触发条件的映射
        ti_hits = 0
        for at in cand_atoms:
            # 常见原子→触发映射
            if at.startswith('DESTROY') and any('ON_DESTROY' in t for t in trig_prof):
                ti_hits += 1
            if at.startswith('SS_') and any('ON_SPECIAL_SUMMON' in t or 'ON_SUMMON' in t for t in trig_prof):
                ti_hits += 1
            if at.startswith('SEARCH') and any('ON_ADD' in t or 'SEARCH' in t for t in trig_prof):
                ti_hits += 0.5
            if at.startswith('SEND_TO_GY') and any('ON_SENT_TO_GY' in t for t in trig_prof):
                ti_hits += 1
            if at.startswith('MILL') and any('ON_SENT_TO_GY' in t or 'ON_MILL' in t for t in trig_prof):
                ti_hits += 1
            if at.startswith('BANISH') and any('ON_BANISH' in t for t in trig_prof):
                ti_hits += 1
            if at.startswith('NEGATE') and any('ON_NEGATE' in t or 'ON_ACTIVATE' in t or 'EndBoard' in str(trig_prof) for t in trig_prof):
                ti_hits += 1
            if at.startswith('DRAW') and any('ON_DRAW' in t for t in trig_prof):
                ti_hits += 0.5
            if at.startswith('RECOVER') and any('ON_RECOVER' in t or 'ON_GAIN' in t for t in trig_prof):
                ti_hits += 0.5
            if at.startswith('BOUNCE') and any('ON_RETURN' in t or 'ON_BOUNCE' in t for t in trig_prof):
                ti_hits += 0.5
            if at.startswith('TRIBUTE') and any('ON_TRIBUTED' in t for t in trig_prof):
                ti_hits += 0.5
            # 通用：候选原子的效果类别（如REMOVAL类）在卡组中有匹配触发？
            atom_category = at.split('_')[0] if '_' in at else at
            if any(atom_category in t for t in trig_prof):
                ti_hits += 0.3

        # TO: 卡组的原子能否触发候选卡的效果？
        to_hits = 0
        for tc in cand_triggers:
            if 'ON_DESTROY' in tc and any(a.startswith('DESTROY') for a in atom_prof):
                to_hits += 1
            if ('ON_SPECIAL_SUMMON' in tc or 'ON_SUMMON' in tc) and any(a.startswith('SS_') for a in atom_prof):
                to_hits += 1
            if 'ON_SENT_TO_GY' in tc and any(a.startswith('SEND_TO_GY') or a.startswith('MILL') for a in atom_prof):
                to_hits += 1
            if 'ON_BANISH' in tc and any(a.startswith('BANISH') for a in atom_prof):
                to_hits += 1
            if 'ON_ADD' in tc and any(a.startswith('SEARCH') for a in atom_prof):
                to_hits += 0.5
            if 'ON_TRIBUTED' in tc and any(a.startswith('TRIBUTE') for a in atom_prof):
                to_hits += 0.5
            if 'ON_DRAW' in tc and any(a.startswith('DRAW') for a in atom_prof):
                to_hits += 0.5
            # 通用匹配
            tc_category = tc.replace('ON_', '').split('_')[0]
            if any(tc_category in a for a in atom_prof):
                to_hits += 0.3

        # 合成 0~10
        raw = ti_hits + to_hits
        return min(raw * 2.0, 10.0)

    def _eval_role_diversity_fast(self, candidate, existing_roles):
        """Evaluate how candidate fills role gaps. 0~10."""
        from scoring.syn import classify_roles_full
        cid = candidate.cid
        if cid not in self._role_cache:
            try:
                self._role_cache[cid] = set(classify_roles_full(candidate, []))
            except Exception:
                self._role_cache[cid] = set()
        cand_roles = self._role_cache[cid]

        role_targets = {'Starter': 8, 'Extender': 8, 'Searcher': 5,
                        'EndBoard': 6, 'Handtrap': 5, 'BoardBreaker': 4, 'Recovery': 3}
        bonus = 0.0
        for role in cand_roles:
            cur = existing_roles.get(role, 0)
            target = role_targets.get(role, 3)
            if cur < target:
                bonus += min((target - cur) * 1.5, 5.0)
            elif cur < target * 1.5:
                bonus += 1.0
        return min(bonus, 10.0)

    # ===== Mutation =====
    def _mutate(self, individual):
        mutated = individual.copy()
        mutated._score = None
        mutated._detail = None
        if self.free_main > 0 and random.random() < self.config.mutation_rate:
            self._mutate_section(mutated, True)
        if self.free_extra > 0 and random.random() < self.config.mutation_rate:
            self._mutate_section(mutated, False)
        return mutated

    def _mutate_section(self, ind, is_main):
        fixed_ids = self.fixed_main_ids if is_main else self.fixed_extra_ids
        pool = self.main_pool if is_main else self.extra_pool
        section = ind.main if is_main else ind.extra

        mutable = [c for c in section if c.cid not in fixed_ids]
        if not mutable:
            return

        # Remove lowest-SYN cards
        if hasattr(ind, '_card_syn') and ind._card_syn:
            worst = sorted(mutable, key=lambda c: ind.get_syn(c.cid))
            worst_pool = worst[:max(1, len(worst) // 4)]
        else:
            worst_pool = mutable

        num_replace = min(self.config.replace_count, len(mutable))
        to_remove = random.sample(worst_pool, min(num_replace, len(worst_pool)))
        for c in to_remove:
            section.remove(c)

        full_context = list(ind.all_cards)
        role_dist = ind.compute_role_distribution()

        for _ in range(len(to_remove)):
            candidates = random.sample(pool, min(self.config.candidate_pool_size, len(pool)))
            valid = [c for c in candidates
                    if sum(1 for x in full_context if x.cid == c.cid) < self._max_copies(c)]
            if not valid:
                section.append(random.choice(pool))
                continue

            # Stage 1: ICP + Trait (fast, 80 -> 10)
            scored = []
            for c in valid:
                icp = self._icp_cache.get(c.cid, 5.0)
                ti_to = self._eval_ti_to_estimate(c, full_context)
                scored.append((c, icp * 0.2 + ti_to * 0.8))
            top_n = min(10, len(scored))
            top = [c for c, _ in sorted(scored, key=lambda x: -x[1])[:top_n]]

            # Stage 2: Role diversity (slow, only top 10)
            best_card = None
            best_score = -1.0
            for candidate in top:
                icp = self._icp_cache.get(candidate.cid, 5.0)
                ti_to = self._eval_ti_to_estimate(candidate, full_context)
                role = self._eval_role_diversity_fast(candidate, role_dist)
                score = (self.config.eval_icp_weight * icp +
                         self.config.eval_ti_to_weight * ti_to +
                         self.config.eval_role_weight * role)
                if score > best_score:
                    best_score = score
                    best_card = candidate

            if best_card is None:
                best_card = random.choice(valid)
            section.append(best_card)
            full_context.append(best_card)

    # ===== Crossover =====
    def _crossover(self, p1, p2):
        child_main = list(self.fixed_main_cards)
        child_extra = list(self.fixed_extra_cards)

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

        fixed_all = self.fixed_main_cards + self.fixed_extra_cards
        self._fill_guided(child_main, gene_main, self.main_size - len(child_main),
                         self.main_pool, fixed_all)
        self._fill_guided(child_extra, gene_extra, self.extra_size - len(child_extra),
                         self.extra_pool, fixed_all)
        return DeckIndividual(child_main, child_extra, self.fixed_main_ids, self.fixed_extra_ids)

    def _fill_guided(self, deck, gene_pool, slots, fallback_pool, fixed_cards):
        existing = list(deck)
        for _ in range(slots):
            pool = gene_pool if gene_pool else fallback_pool
            candidates = pool[:min(40, len(pool))]
            valid = [c for c in candidates
                    if sum(1 for x in existing if x.cid == c.cid) < self._max_copies(c)]
            if not valid:
                card = random.choice(fallback_pool)
            else:
                context = list(existing) + list(fixed_cards)

                # Build role dist for context
                from scoring.syn import classify_roles_full
                role_dist = {}
                for c in context:
                    oid = c.cid
                    if oid not in self._role_cache:
                        try:
                            self._role_cache[oid] = set(classify_roles_full(c, []))
                        except Exception:
                            self._role_cache[oid] = set()
                    for r in self._role_cache[oid]:
                        role_dist[r] = role_dist.get(r, 0) + 1

                # Stage 1: ICP + Trait
                scored = []
                for c in valid:
                    icp = self._icp_cache.get(c.cid, 5.0)
                    ti_to = self._eval_ti_to_estimate(c, context)
                    scored.append((c, icp * 0.2 + ti_to * 0.8))
                top_n = min(5, len(scored))
                top = [c for c, _ in sorted(scored, key=lambda x: -x[1])[:top_n]]

                # Stage 2: Role
                best_card = None
                best_score = -1.0
                for candidate in top:
                    icp = self._icp_cache.get(candidate.cid, 5.0)
                    ti_to = self._eval_ti_to_estimate(candidate, context)
                    role = self._eval_role_diversity_fast(candidate, role_dist)
                    score = (self.config.eval_icp_weight * icp +
                             self.config.eval_ti_to_weight * ti_to +
                             self.config.eval_role_weight * role)
                    if score > best_score:
                        best_score = score
                        best_card = candidate

                if best_card is None:
                    best_card = random.choice(valid)
                card = best_card

            deck.append(card)
            existing.append(card)
            if card in gene_pool:
                gene_pool.remove(card)

    # ===== Scoring (per-generation Pool, like original) =====
    def _ensure_pool(self):
        """惰性建 Pool（worker 载入全池pkl一次），跨代复用。"""
        if self._pool is None:
            self._pool = Pool(processes=self.config.num_workers,
                              initializer=_init_worker, initargs=(self.cards_pkl_path,))
        return self._pool

    def _score_all(self):
        unscored = [(i, ind) for i, ind in enumerate(self.population) if ind.score is None]
        if not unscored:
            return
        tasks = [[c.cid for c in ind.all_cards] for _, ind in unscored]
        results = self._ensure_pool().map(_score_one_deck, tasks)
        for (idx, ind), result in zip(unscored, results):
            ind.set_score(result['score'], {
                'avg_icp': result['avg_icp'], 'avg_acc': result['avg_acc'],
                'avg_syn': result['avg_syn'], 'avg_eff': result['avg_eff'],
                'avg_coh': result.get('avg_coh', 10.0),
                'coh_mult': result.get('coh_mult', 1.0),
                'cards': result.get('cards', [])})

    # ===== Main loop =====
    def run(self):
        print(f"\n{'='*60}")
        print(f"遗传算法 (v2 修复版, {self.config.num_workers} workers)")
        print(f"{'='*60}")
        print(f"  固定主卡: {len(self.fixed_main_cards)} 槽, 固定额外: {len(self.fixed_extra_cards)} 槽")
        print(f"  需填充: 主卡 {self.free_main} 槽, 额外 {self.free_extra} 槽")
        print(f"  候选池: 主卡 {len(self.main_pool)} 张, 额外 {len(self.extra_pool)} 张")
        print(f"  种群: {self.config.population_size}, 代数: {self.config.generations}")
        print(f"  收敛: 最少{self.config.min_generations}代, "
              f"窗口{self.config.convergence_window}代, 阈值{self.config.convergence_threshold}")

        if not self.population:
            self.initialize()

        for gen in range(self.config.generations):
            t0 = time.time()
            print(f"\n--- 第 {gen+1}/{self.config.generations} 代 ---")
            self._role_cache.clear()

            t_s = time.time()
            self._score_all()
            t_score = time.time() - t_s

            scores = [ind.score for ind in self.population if ind.score and ind.score > 0]
            if not scores:
                print("  无有效评分")
                break
            avg = sum(scores) / len(scores)
            best = max(scores)
            best_ind = max(self.population, key=lambda ind: ind.score or 0)
            detail = best_ind._detail or {}
            stat = {'gen': gen+1, 'avg': round(avg,1), 'best': round(best,1),
                    'icp': round(detail.get('avg_icp',0),1),
                    'acc': round(detail.get('avg_acc',0),1),
                    'syn': round(detail.get('avg_syn',0),1)}
            self.generation_stats.append(stat)
            coh = detail.get('avg_coh', 10.0)
            cmult = detail.get('coh_mult', 1.0)
            print(f"  均={avg:.1f} 优={best:.1f} ICP={stat['icp']} "
                  f"ACC={stat['acc']} SYN={stat['syn']} COH={coh:.1f} 评分{t_score:.1f}s")

            if gen >= self.config.min_generations:
                w = self.config.convergence_window
                recent = [s['best'] for s in self.generation_stats[-w:]]
                if max(recent) - min(recent) < self.config.convergence_threshold:
                    print(f"  收敛（最近{w}代波动={max(recent)-min(recent):.1f} < "
                          f"{self.config.convergence_threshold}）")
                    break

            ranked = sorted(self.population, key=lambda ind: ind.score or 0, reverse=True)
            new_pop = [ranked[i].copy() for i in range(self.config.elite_count)]

            t_m = time.time()
            while len(new_pop) < self.config.population_size:
                if random.random() < 0.6:
                    p1 = self._tournament_select()
                    p2 = self._tournament_select()
                    child = self._crossover(p1, p2)
                else:
                    child = self._tournament_select().copy()
                child = self._mutate(child)
                new_pop.append(child)
            t_mutate = time.time() - t_m

            self.population = new_pop[:self.config.population_size]
            print(f"  评分{t_score:.1f}s 变异交叉{t_mutate:.1f}s 总{time.time()-t0:.1f}s")

        print(f"\n最终评分...")
        self._score_all()
        best = max(self.population, key=lambda ind: ind.score or 0)
        if self._pool is not None:
            self._pool.close()
            self._pool.join()
            self._pool = None
        return best

    def print_result(self, best):
        print(f"\n{'='*60}")
        print(f"最优卡组  总分: {best.score:.1f}")
        print(f"{'='*60}")
        if best._detail:
            d = best._detail
            coh = d.get('avg_coh', 10.0)
            cmult = d.get('coh_mult', 1.0)
            print(f"  ICP={d['avg_icp']} ACC={d['avg_acc']} SYN={d['avg_syn']} EFF={d['avg_eff']} COH={coh:.1f} (×{cmult:.3f})")
        print(f"\n主卡组 ({len(best.main)}张):")
        for c in best.main:
            marker = " [固定]" if c.cid in self.fixed_main_ids else ""
            print(f"  {c.cname} ×{best.main.count(c)}{marker}")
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
    p = argparse.ArgumentParser(description="遗传算法 v2")
    p.add_argument("--fixed", type=int, action="append", default=[])
    p.add_argument("--fixed-extra", type=int, action="append", default=[])
    p.add_argument("--main-size", type=int, default=40)
    p.add_argument("--extra-size", type=int, default=15)
    p.add_argument("--population", type=int, default=200)
    p.add_argument("--generations", type=int, default=200)
    p.add_argument("--elite", type=int, default=10)
    p.add_argument("--mutation-rate", type=float, default=0.6)
    p.add_argument("--replace-count", type=int, default=2)
    p.add_argument("--candidate-pool", type=int, default=80)
    p.add_argument("--temperature", type=float, default=0.4)
    p.add_argument("--workers", type=int, default=0)
    p.add_argument("--main-pool-limit", type=int, default=0)
    p.add_argument("--extra-pool-limit", type=int, default=0)
    p.add_argument("--pool-file", type=str, default="")
    p.add_argument("--ydk", type=str, default="best_deck.ydk")
    args = p.parse_args()

    base = os.path.dirname(os.path.abspath(__file__))
    cards_path = os.path.join(base, 'precomputed_cards_cards.pkl')
    print(f"加载预解析卡片: {cards_path}")
    t0 = time.time()
    with open(cards_path, 'rb') as f:
        all_cards = pickle.load(f)
    print(f"  {len(all_cards)} 张卡 ({time.time()-t0:.1f}s)")

    if not args.fixed and not args.pool_file:
        print("错误: 需要 --fixed CARD_ID 或 --pool-file")
        return

    config = GAConfig(
        population_size=args.population, generations=args.generations,
        elite_count=args.elite, mutation_rate=args.mutation_rate,
        replace_count=args.replace_count, candidate_pool_size=args.candidate_pool,
        sampling_temperature=args.temperature, num_workers=args.workers)

    ga = GuidedGAParallel(all_cards=all_cards, cards_pkl_path=cards_path,
        fixed_main_ids=args.fixed, fixed_extra_ids=args.fixed_extra,
        main_size=args.main_size, extra_size=args.extra_size, config=config)

    if args.pool_file:
        with open(args.pool_file, 'rb') as f:
            pool_data = pickle.load(f)
        ga.set_pool(pool_data['main_pool'], pool_data['extra_pool'],
                    pool_data.get('card_max_copies'))
        print(f"从池文件加载: 主卡 {len(pool_data['main_pool'])} 张, 额外 {len(pool_data['extra_pool'])} 张")
    else:
        if args.main_pool_limit > 0:
            ga.main_pool = sorted(ga.main_pool, key=lambda c: ga._icp_cache.get(c.cid,0), reverse=True)
            ga.main_pool = ga.main_pool[:args.main_pool_limit]
            print(f"主卡候选池缩减至: {len(ga.main_pool)}")
        if args.extra_pool_limit > 0:
            ga.extra_pool = sorted(ga.extra_pool, key=lambda c: ga._icp_cache.get(c.cid,0), reverse=True)
            ga.extra_pool = ga.extra_pool[:args.extra_pool_limit]
            print(f"额外候选池缩减至: {len(ga.extra_pool)}")

    best = ga.run()
    ga.print_result(best)

    ydk = os.path.join(base, args.ydk)
    with open(ydk, 'w', encoding='utf-8') as f:
        f.write("#created by genetic_search_parallel.py v2\n#main\n")
        for c in best.main:
            f.write(f"{c.cid}\n")
        f.write("#extra\n")
        for c in best.extra:
            f.write(f"{c.cid}\n")
        f.write("!side\n")
    print(f"\n卡组已保存: {ydk}")


if __name__ == '__main__':
    main()
