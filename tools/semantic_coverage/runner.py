# -*- coding: utf-8 -*-
"""runner — 两阶段执行：parse（解析+渲染，多进程）/ score（编码+对齐，单进程多线程）。

历史坑：曾把模型放进 40 个 worker 各自加载、小批次编码——全池 60 分钟超时。
现在 parse 阶段不碰模型（40 进程 76s），score 阶段单进程 torch.set_num_threads
大批次编码（1.7 万文本对 41-54s）。改动执行结构前先想清楚这个。

历史坑：parse worker 曾 `except: return ''` 静默吞异常——渲染炸了的卡从输出里
凭空消失，看起来像"渲染空卡"。现在异常写入 <out>.errors.log 带堆栈。
"""
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.environ.get('YUGINU_ROOT')
if not _ROOT:
    # 仓库根 = 本文件上两级；若 cwd 直接有 scorer/+cards.cdb（HPC pool_run 布局）则用 cwd
    cand = os.path.abspath(os.path.join(_HERE, '..', '..'))
    _ROOT = os.getcwd() if os.path.exists(os.path.join(os.getcwd(), 'cards.cdb')) else cand
_SCORER = os.path.join(_ROOT, 'scorer')
if _SCORER not in sys.path:
    sys.path.insert(0, _SCORER)

SEPARATOR = '\x01'
FIELD_SEP = '\x02'
DELIM = '\t'

from .segment import segment_text
from .render import sanitize, render_group


def _init_worker():
    global _db
    from database.card_db import CardDatabase
    _db = CardDatabase(os.path.join(_ROOT, 'cards.cdb'), os.path.join(_ROOT, 'strings.conf'))


def parse_worker(task):
    """(idx, cid) → (idx, cid, payload)。payload = 组列表/段列表/前导，控制符分片。
    异常不再静默：写 <out>.errors.log。"""
    idx, cid, errlog = task
    try:
        from parser.text_parser import segment_card
        from model.card import (ROW_MAIN, ROW_PENDULUM, ROW_DECLARATION,
                                iter_effect_groups_full)
        card = _db.get_card(cid)
        if card is None:
            return idx, cid, ''
        # 原文必须在 segment_card 之前取：segment 会把灵摆文本搬进 ROW_PENDULUM
        # 并清空 cdesc（灵摆卡曾因此全部被误判"无文本"丢弃）。
        raw_text = card.cdesc or ''
        c = segment_card(card)
        groups = [render_group(full)
                  for row in (ROW_MAIN, ROW_PENDULUM, ROW_DECLARATION)
                  for _, full, _ in iter_effect_groups_full(c, row)]
        groups = [g for g in groups if g]
        if not groups:
            return idx, cid, ''
        pre, segs = segment_text(raw_text)
        if not segs:
            return idx, cid, ''
        sep = lambda xs: SEPARATOR.join(sanitize(x) for x in xs)  # noqa: E731
        return idx, cid, f'{sep(groups)}{DELIM}{sep(segs)}{DELIM}{sanitize(pre)}'
    except Exception as e:
        import traceback
        try:
            with open(errlog, 'a', encoding='utf-8') as f:
                f.write(f'[{cid}] {type(e).__name__}: {e}\n{traceback.format_exc()[-500:]}\n')
        except Exception:
            pass
        return idx, cid, ''


def run_parse(lo: int, hi: int, out_path: str, workers: int = 40):
    from multiprocessing import Pool
    _init_worker()
    cards = _db.get_all_cards()[lo:hi]
    tasks = [(i, getattr(c, 'cid', lo + i), out_path + '.errors.log')
             for i, c in enumerate(cards)]
    t0 = time.time()
    n = 0
    with open(out_path, 'w', encoding='utf-8') as f:
        with Pool(workers, initializer=_init_worker) as pool:
            for idx, cid, payload in pool.imap(parse_worker, tasks, chunksize=20):
                if payload:
                    f.write(f'{lo + idx}{DELIM}{cid}{DELIM}{payload}\n')
                n += 1
                if n % 3000 == 0:
                    f.flush()
                    print(f'  ...{n} ({time.time() - t0:.0f}s)', flush=True)
    print(f'parse done {n} cards in {time.time() - t0:.0f}s -> {out_path}', flush=True)


def run_score(parse_path: str, out_path: str, threads: int = 40, model_name: str = None):
    import numpy as np
    import torch
    from sentence_transformers import SentenceTransformer
    from .align import dp_align, card_score

    model_name = model_name or os.environ.get('SIM_MODEL', 'BAAI/bge-small-zh-v1.5')
    torch.set_num_threads(threads)
    model = SentenceTransformer(model_name, device='cpu')

    rows = []
    for line in open(parse_path, encoding='utf-8'):
        p = line.rstrip('\n').split(DELIM)
        if len(p) < 5:
            continue
        groups = [x for x in p[2].split(SEPARATOR) if x]
        segs = [x for x in p[3].split(SEPARATOR) if x]
        if groups and segs:
            rows.append((int(p[0]), p[1], groups, segs, p[4]))
    print(f'待编码卡: {len(rows)}，组: {sum(len(r[2]) for r in rows)}，段: {sum(len(r[3]) for r in rows)}', flush=True)
    t0 = time.time()
    G = ['这是一张游戏王卡牌效果：' + g for r in rows for g in r[2]]
    S = ['这是一张游戏王卡牌效果：' + s for r in rows for s in r[3]]
    P = ['这是一张游戏王卡牌效果：' + r[4] for r in rows if r[4]]
    EG = model.encode(G, batch_size=256, convert_to_numpy=True, show_progress_bar=True)
    ES = model.encode(S, batch_size=256, convert_to_numpy=True, show_progress_bar=True)
    EP = model.encode(P, batch_size=256, convert_to_numpy=True, show_progress_bar=True) if P else None
    EG /= np.linalg.norm(EG, axis=1, keepdims=True)
    ES /= np.linalg.norm(ES, axis=1, keepdims=True)
    if EP is not None:
        EP /= np.linalg.norm(EP, axis=1, keepdims=True)
    print(f'编码完成 {time.time() - t0:.0f}s', flush=True)

    gi = si = pi = 0
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write('# 列: idx\tcid\tscore\tn_unmatched_groups\tn_unmatched_segments\t'
                'n_thin_groups\tn_pre_matched\tworst_group\tworst_segment\n')
        for idx, cid, groups, segs, pre in rows:
            ng, ns = len(groups), len(segs)
            g = EG[gi:gi + ng]; gi += ng
            s = ES[si:si + ns]; si += ns
            M = g @ s.T
            if pre and EP is not None:
                pre_sim = g @ EP[pi]; pi += 1
            else:
                pre_sim = None
            matched, n_ug, n_us = dp_align(M, pre_sim)
            score, wg, ws, n_thin, n_pre = card_score(matched, groups, segs, pre)
            f.write(f'{idx}{DELIM}{cid}{DELIM}{score:.4f}{DELIM}{n_ug}{DELIM}{n_us}'
                    f'{DELIM}{n_thin}{DELIM}{n_pre}{DELIM}{wg}{DELIM}{ws}\n')
    print(f'done -> {out_path}', flush=True)


def main(argv):
    if len(argv) >= 2 and argv[1] == 'parse':
        lo, hi = (int(argv[2]), int(argv[3])) if len(argv) >= 4 else (0, 14810)
        out = argv[4] if len(argv) >= 5 else os.path.join(_ROOT, '_sim_parse.tsv')
        run_parse(lo, hi, out, workers=int(os.environ.get('SIM_WORKERS', '40')))
    elif len(argv) >= 2 and argv[1] == 'score':
        parse_path = argv[2] if len(argv) >= 3 else os.path.join(_ROOT, '_sim_parse.tsv')
        out = argv[3] if len(argv) >= 4 else os.path.join(_ROOT, '_sim_scores.tsv')
        run_score(parse_path, out, threads=int(os.environ.get('SIM_THREADS', '40')))
    else:
        print(__doc__)
        print('用法:\n'
              '  python -m tools.semantic_coverage.runner parse [lo hi] [out]\n'
              '  python -m tools.semantic_coverage.runner score [parse_tsv] [out_tsv]\n'
              '环境变量: SIM_WORKERS/SIM_THREADS/SIM_MODEL/YUGINU_ROOT')


if __name__ == '__main__':
    main(sys.argv)
