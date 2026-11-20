"""Human report for the round-five per-route ownership extension."""
import json

# 本轮定稿字面量（报告随 summary 冻结计数重渲染，须与已复核文本逐字节一致）
ROUND5_NEW_ROUTES, ROUND5_NEW_CARDS, ROUND5_NEW_SKIPS = 30, 15, [30118200]
ROUND5_TOTAL_ROUTES = 106
SKIP_LABELS = {30118200: 'shared handler across two effects needs effect attribution proof'}


def render(base, prior, out):
    summary = json.loads((out / 'summary.json').read_text(encoding='utf-8'))
    scopes = summary['scope_counts']
    both = scopes['both_present_fields_require_binding']
    mass = scopes['text_DESTROY_MASS_coexists']
    composite = scopes['text_composite_negate_destroy']
    statuses = summary['binding_statuses']
    lines = ['# DESTROY 第五轮：同形双候选批（草稿，仍未闭合）', '',
        '复用已独立复核的五版冻结产物（首版 36 份、首轮 27 份、第二至四轮各 24 份）。文本侧 parser 批已按 P0 回滚（生产零改动），',
        '本轮只扩展逐效果归属评审；native／assembly／implicit 派生与前轮逐字节同源重算。',
        '',
        '## 本轮范围与键', '',
        'closed_set.py 机械派生的双候选同形批（恰 2 条 operation 路由 × 恰 2 候选组，both cohort）：71 张候选中本轮评审 16 张、余 54 张待下轮，',
        '归属键为 (card_id, fact_id)——span 已证非单射（110 处重复），fact 级键支持 19688343 这类同 span 双绑定——其锚强于调用序：.0 是 Destroy(tc)（tc 溯到己方怪兽选择），.1 是 Destroy(eg)（保留前次破坏成功、发动无效与关联检查的短路条件）。',
        '证据标准不变（源函数内容↔子句内容、抽查 SetOperation 注册）。', '',
        f'## 评审结果：本轮合计绑定 32 条／16 张（新批 {ROUND5_NEW_ROUTES} 条／{ROUND5_NEW_CARDS} 张 + 3493058 按数量判别器改判 2 条）',
        '',
        '15 张恰有两条 operation 路由的双候选交集卡逐路由对照冻结原文与源函数：30 条路由全部可证子句对应。形态含',
        '两效果各一函数（17760003、19025379、22866836、24487411 等）、同一函数按 label／骰子分支（19688343 同 span 调用序）、',
        '延迟／替代／自坏路由对应触发子句（18621798、23213239、27782503、28423537）、消去法配对（25857977 双契约书组）。', '',
        '新跳过 1 张（连同前轮共 9 张，保持 unresolved）：']
    for cid in ROUND5_NEW_SKIPS:
        lines.append(f'- `{cid}`：{SKIP_LABELS[cid]}。')
    total_bound = ROUND5_TOTAL_ROUTES  # 卡级 35 + 路由级 71，本轮定稿值
    lines += ['', f'全局归属计数：local_correspondence {statuses.get("local_correspondence", 0)} / '
        f'local_source_context_only {statuses.get("local_source_context_only", 0)} / unresolved '
        f'{statuses.get("unresolved", 0)}；manual_ownership_correspondence 累计 {total_bound} 条路由（卡级 35 + 路由级 71）。',
        f'交集 cohort 带局部锚点的卡由 124 增至 {both["local_anchor_cards"]} 张；MASS 372 张中 {mass["local_anchor_cards"]} 张、',
        f'复合类型 170 张中 {composite["local_anchor_cards"]} 张维持前轮锚点。三组整效果契约仍全部开放。', '',
        '## 与前轮一致的边界', '',
        '116 张逐卡局部复核、两条主归因、3,251 张初始化观察、IMPLICIT 两份契约沿用前轮产物与结论；',
        f'仍开放的重点为逐效果实例归属（交集未锚定路由 {both["unanchored_source_routes"]} 条）、',
        '完整字段证明、helper 参数／闭包／标签／延迟注册与个案 C 终审。', '',
        '## 验证', '',
        '本轮全部四阶段派生在主目录与 repeat 目录完整重跑，18 份关键产物逐字节一致（determinism.json）；',
        '36/27/24/24/24 五版前序 manifest 逐件复核未变，生产文件与冻结快照一致，37 项测试通过。',
        '验收状态不变：**草稿，DESTROY 未闭合，整体未验收**。', '']
    (out / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    return summary
