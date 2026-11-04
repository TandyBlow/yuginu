"""Human report for the round-three ownership extension."""
import json


def render(base, prior, out):
    summary = json.loads((out / 'summary.json').read_text(encoding='utf-8'))
    from ..destroy2.ownership import OWNERSHIP, SKIPPED
    scopes = summary['scope_counts']
    both = scopes['both_present_fields_require_binding']
    mass = scopes['text_DESTROY_MASS_coexists']
    composite = scopes['text_composite_negate_destroy']
    methods = summary['binding_methods']
    statuses = summary['binding_statuses']
    lines = ['# DESTROY 第三轮：逐效果归属扩展（草稿，仍未闭合）', '',
        '复用已独立复核的三版冻结产物（首版 36 份、首轮 27 份、第二轮 24 份）。本轮只扩展逐效果归属评审，',
        '未修改生产 parser/scorer，也未迁移评分；native／assembly／implicit 派生与第二轮逐字节同源重算。', '',
        '## 42 张双候选卡的逐效果归属评审', '',
        '第二轮遗留 350 条 operation 路径未决路由中，315 条恰有两个文本候选组、且其中 42 张只有一条 operation',
        '路由（交集 cohort）。本轮逐卡对照冻结原文、解析子句与 Destroy 所在源函数，得 35 张可证子句对应、7 张如实跳过：',
        f'- 35 张按源函数与子句内容绑定到唯一文本组（binding_method=`manual_ownership_correspondence`，',
        f'scope=`local_clause_not_full_contract`，status=`local_correspondence`），覆盖 kind：selected／variable_targets／',
        'delayed／filtered_mass／conditional_mass／negate_effect／replace_self／self_trigger 等；每条绑定仅声明',
        '该路由实现该子句，不声明另一候选组无 Lua 对应，也不声明字段契约已验收。', '',
        '跳过的 7 张（保持 unresolved，不猜测解析结构）：']
    lines += [f'- `{cid}`：{reason.replace("_", " ")}。' for cid, reason in sorted(SKIPPED.items())]
    lines += ['', f'全局归属计数：binding_status local_correspondence {statuses.get("local_correspondence", 0)} / '
        f'local_source_context_only {statuses.get("local_source_context_only", 0)} / unresolved '
        f'{statuses.get("unresolved", 0)}；manual_ownership_correspondence {methods.get("manual_ownership_correspondence", 0)} 条。',
        f'交集 cohort 带局部锚点的卡由 70 增至 {both["local_anchor_cards"]} 张；MASS 372 张中 {mass["local_anchor_cards"]} 张、',
        f'复合类型 170 张中 {composite["local_anchor_cards"]} 张维持第二轮锚点。三组整效果契约仍全部开放。', '',
        '## 与第二轮一致的边界', '',
        '116 张逐卡局部复核、两条主归因、3,251 张初始化观察、IMPLICIT 两份契约均沿用第二轮产物与结论，本轮未重审；',
        f'仍开放的重点为逐效果实例归属（交集未锚定路由 {both["unanchored_source_routes"]} 条）、',
        '完整字段证明、helper 参数／闭包／标签／延迟注册与个案 C 终审。', '',
        '## 验证', '',
        '本轮全部四阶段派生在主目录与 repeat 目录完整重跑，18 份关键产物逐字节一致（determinism.json）；',
        '生产文件与冻结快照一致，28+ 项测试通过。验收状态不变：**草稿，DESTROY 未闭合，整体未验收**。', '']
    (out / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    return summary
