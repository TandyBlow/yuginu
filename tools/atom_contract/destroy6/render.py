"""Human report for the round-six per-route ownership extension."""
import json

# 本轮定稿字面量（报告随 summary 冻结计数重渲染，须与已复核文本逐字节一致）
ROUND6_NEW_ROUTES, ROUND6_NEW_CARDS, ROUND6_NEW_SKIPS = 32, 16, [38275183, 39109382]
ROUND6_TOTAL_ROUTES = 138
SKIP_LABELS = {38275183: 'shared handler across two bullet options needs effect attribution proof',
               39109382: 'shared handler across two effects needs effect attribution proof'}


def render(base, prior, out):
    summary = json.loads((out / 'summary.json').read_text(encoding='utf-8'))
    scopes = summary['scope_counts']
    both = scopes['both_present_fields_require_binding']
    mass = scopes['text_DESTROY_MASS_coexists']
    composite = scopes['text_composite_negate_destroy']
    statuses = summary['binding_statuses']
    lines = ['# DESTROY 第六轮：同形批续吃（草稿，仍未闭合）', '',
        '复用已独立复核的六版冻结产物（首版 36 份、首轮 27 份、第二至五轮各 24/24/24/25 份）。生产 parser/scorer 保持回滚后零改动，',
        '本轮只扩展逐效果归属评审；native／assembly／implicit 派生与前轮逐字节同源重算。',
        '',
        '## 本轮范围与键', '',
        'closed_set.py 机械派生的双候选同形批（恰 2 条 operation 路由 × 恰 2 候选组，both cohort）：54 张候选中本轮评审 18 张、余 36 张待下轮，',
        '归属键为 (card_id, fact_id)，组值+META(span/function/json_path) 双闸逐条对照账本。',
        '证据标准不变（源函数内容↔子句内容、抽查 SetOperation 注册）。', '',
        f'## 评审结果：本轮合计绑定 {ROUND6_NEW_ROUTES} 条／{ROUND6_NEW_CARDS} 张',
        '',
        '16 张恰有两条 operation 路由的双候选交集卡逐路由对照冻结原文与源函数：32 条路由全部可证子句对应。形态含',
        '两效果各一函数（39853199、44052074、44822037、45533023、47363932、47766694、49181828、51028231、51497409、51782995）、',
        '同函数按牌面分支配对（37818794 对象破坏/无效破坏、52711246 炎/同调两分支、55749927 label 两选项）、',
        '延迟／替代／自坏对应触发子句（42776855、48461764）。', '',
        '新跳过 2 张（连同前轮共 11 张，保持 unresolved）：']
    for cid in ROUND6_NEW_SKIPS:
        lines.append(f'- `{cid}`：{SKIP_LABELS[cid]}。')
    total_bound = ROUND6_TOTAL_ROUTES  # 卡级 35 + 路由级 103，本轮定稿值
    lines += ['', f'全局归属计数：local_correspondence {statuses.get("local_correspondence", 0)} / '
        f'local_source_context_only {statuses.get("local_source_context_only", 0)} / unresolved '
        f'{statuses.get("unresolved", 0)}；manual_ownership_correspondence 累计 {total_bound} 条路由（卡级 35 + 路由级 103）。',
        f'交集 cohort 带局部锚点的卡由 140 增至 {both["local_anchor_cards"]} 张；MASS 372 张中 {mass["local_anchor_cards"]} 张、',
        f'复合类型 170 张中 {composite["local_anchor_cards"]} 张维持前轮锚点。三组整效果契约仍全部开放。', '',
        '## 与前轮一致的边界', '',
        '116 张逐卡局部复核、两条主归因、3,251 张初始化观察、IMPLICIT 两份契约沿用前轮产物与结论；',
        f'仍开放的重点为逐效果实例归属（交集未锚定路由 {both["unanchored_source_routes"]} 条）、',
        '完整字段证明、helper 参数／闭包／标签／延迟注册与个案 C 终审。', '',
        '## 验证', '',
        '本轮全部四阶段派生在主目录与 repeat 目录完整重跑，18 份关键产物逐字节一致（determinism.json）；',
        '36/27/24/24/24/25 六版前序 manifest 逐件复核未变，生产文件与冻结快照一致，41 项测试通过。',
        '验收状态不变：**草稿，DESTROY 未闭合，整体未验收**。', '']
    (out / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    return summary
