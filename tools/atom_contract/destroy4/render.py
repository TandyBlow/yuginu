"""Human report for the round-four per-route ownership extension."""
import json

# 本轮定稿字面量（报告随 summary 冻结计数重渲染，须与已复核文本逐字节一致）
ROUND4_ROUTES, ROUND4_ROUTE_CARDS, ROUND4_NEW_SKIPS = 39, 20, [3493058, 5133471]
SKIP_LABELS = {3493058: 'identical shape atoms across dice branches no order proof',
               5133471: 'shared handler across two effects shape identical groups'}


def render(base, prior, out):
    summary = json.loads((out / 'summary.json').read_text(encoding='utf-8'))
    scopes = summary['scope_counts']
    both = scopes['both_present_fields_require_binding']
    mass = scopes['text_DESTROY_MASS_coexists']
    composite = scopes['text_composite_negate_destroy']
    statuses = summary['binding_statuses']
    lines = ['# DESTROY 第四轮：逐路由归属扩展（草稿，仍未闭合）', '',
        '复用已独立复核的四版冻结产物（首版 36 份、首轮 27 份、第二/三轮各 24 份）。本轮只扩展逐效果归属评审，',
        '未修改生产 parser/scorer，也未迁移评分；native／assembly／implicit 派生与前轮逐字节同源重算。', '',
        '## 封闭集口径的更新', '',
        '第三轮同口径（单 operation 路由 + 交集 cohort）在残余里只剩第三轮已跳过的 7 张——该封闭集已无新工作。',
        '本轮把归属键从卡级细化为 (card_id, span) 路由级：多路由卡的每个 Destroy 调用点独立评审、独立绑定，',
        '证据标准不变（源函数内容↔子句内容、抽查 SetOperation 注册）。', '',
        f'## 评审结果：{ROUND4_ROUTES} 条路由 / {ROUND4_ROUTE_CARDS} 张双路由卡',
        '',
        '20 张恰有两条 operation 路由的交集卡逐路由对照冻结原文与源函数：39 条路由全部可证子句对应，含三类形态——',
        '两效果各一函数各归其组（如 35699、1580833、1953925）；同一函数按 label／硬币分支各归其组',
        '（如 2196767 硬币、14756848 label、14934922、17151328）；延迟／替代／自坏路由',
        '与其触发子句对应（如 1580833 repop、11232355 sdop、12670770 sdesop）。', '',
        '新跳过 2 张（连同第三轮共 9 张，保持 unresolved）：']
    for cid in ROUND4_NEW_SKIPS:
        lines.append(f'- `{cid}`：{SKIP_LABELS[cid]}。')
    total_bound = 74  # 卡级 35 + 路由级 39，本轮定稿值
    lines += ['', f'全局归属计数：local_correspondence {statuses.get("local_correspondence", 0)} / '
        f'local_source_context_only {statuses.get("local_source_context_only", 0)} / unresolved '
        f'{statuses.get("unresolved", 0)}；manual_ownership_correspondence 累计 {total_bound} 条路由（卡级 35 + 路由级 39）。',
        f'交集 cohort 带局部锚点的卡由 105 增至 {both["local_anchor_cards"]} 张；MASS 372 张中 {mass["local_anchor_cards"]} 张、',
        f'复合类型 170 张中 {composite["local_anchor_cards"]} 张维持前轮锚点。三组整效果契约仍全部开放。', '',
        '## 与前轮一致的边界', '',
        '116 张逐卡局部复核、两条主归因、3,251 张初始化观察、IMPLICIT 两份契约沿用前轮产物与结论；',
        f'仍开放的重点为逐效果实例归属（交集未锚定路由 {both["unanchored_source_routes"]} 条）、',
        '完整字段证明、helper 参数／闭包／标签／延迟注册与个案 C 终审。', '',
        '## 验证', '',
        '本轮全部四阶段派生在主目录与 repeat 目录完整重跑，18 份关键产物逐字节一致（determinism.json）；',
        '36/27/24/24 四版前序 manifest 逐件复核未变，生产文件与冻结快照一致，32 项测试通过。',
        '验收状态不变：**草稿，DESTROY 未闭合，整体未验收**。', '']
    (out / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    return summary
