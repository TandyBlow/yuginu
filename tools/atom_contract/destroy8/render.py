"""Human report for the round-eight per-route ownership extension."""
import json

# 本轮定稿字面量（动态计数读 summary/verification；字面量与活表互锁由 test_destroy8 把关）
ROUND8_NEW_ROUTES, ROUND8_NEW_CARDS, ROUND8_NEW_SKIPS = 34, 17, [99940363]
ROUND8_TOTAL_ROUTES = 206  # 卡级 35 + 路由级 171
ROUND8_PRIOR_ANCHOR_CARDS = 173
ROUND8_TITLE = '# DESTROY 第八轮：同形双候选批收官（草稿，整体仍未闭合）'
SKIP_LABELS = {99940363: 'shared handler across two effects with identical set-card targets '
                         '(last 5133471-family case); registration-order proof required'}


def render(base, prior, out):
    summary = json.loads((out / 'summary.json').read_text(encoding='utf-8'))
    checks = json.loads((out / 'verification.json').read_text(encoding='utf-8'))
    scopes = summary['scope_counts']
    both = scopes['both_present_fields_require_binding']
    mass = scopes['text_DESTROY_MASS_coexists']
    composite = scopes['text_composite_negate_destroy']
    statuses = summary['binding_statuses']
    chain = '/'.join(map(str, checks['baseline_artifacts_checked']))
    lines = [ROUND8_TITLE, '',
        '复用已独立复核的八版冻结产物（首版 36 份、首轮 27 份、第二至七轮各 24/24/24/25/25/25 份）。生产 parser/scorer 保持回滚后零改动，',
        '本轮只扩展逐效果归属评审；native／assembly／implicit 派生与前轮逐字节同源重算。',
        '',
        '## 本轮范围与键', '',
        'closed_set.py 机械派生的双候选同形批（恰 2 条 operation 路由 × 恰 2 候选组，both cohort）：上轮余下的 18 张候选本轮全部评审完毕——',
        '17 卡 34 条路由全绑定、99940363 跳过，同形残余归零，剩余闸门转出同形批。',
        '归属键为 (card_id, fact_id)，组值+META(span/function/json_path) 双闸逐条对照账本。',
        '证据标准不变（源函数内容↔子句内容、抽查 SetOperation 注册）。', '',
        f'## 评审结果：本轮合计绑定 {ROUND8_NEW_ROUTES} 条／{ROUND8_NEW_CARDS} 张',
        '',
        '17 张恰有两条 operation 路由的双候选交集卡逐路由对照冻结原文与源函数：34 条路由全部可证子句对应。形态含',
        '两效果各一函数（替代破坏族 90397998、95519486，并复认七轮 73193552；对象破坏族 82466274、87468732、89544521、89824842；',
        'mass+对象对 78783557 ①单体非取对象/②DESTROY_MASS、89477759，并复认前批 64182380、70117791；75775867、88176533、98462037 亦各为两函数）、',
        '双行区分（78744660、92487128：灵摆行 (1,·) s.thop 自破、怪兽行群体破坏，与解析器 row 分配一致）、',
        'token REASON_RULE 状态性自坏（93130021：e6 由 XX03 创建并 RegisterEffect 至衍生物，IsRelateToCard 断链即 REASON_RULE 破坏 token 本体；',
        '组 (1,3) 为多原子组，SS_SELF_FROM_GY 系衍生物特召误发，绑定只证破坏子句）、延迟放置破坏（97417863）、',
        '骰子值判别（76895648：●5 对方场上 1 只单体、非取对象破坏/●6 自破，按判据值 5/6 与源码序）、',
        '多原子组（92359409 组 (1,3) 含 DESTROY+NEGATE_EFFECT_AND_DESTROY，沿 71801447 口径绑定不代表全组成立）。', '',
        '新跳过 1 张（连同前轮共 13 张，保持 unresolved）：']
    for cid in ROUND8_NEW_SKIPS:
        lines.append(f'- `{cid}`：{SKIP_LABELS[cid]}。')
    lines += ['', f'全局归属计数：local_correspondence {statuses.get("local_correspondence", 0)} / '
        f'local_source_context_only {statuses.get("local_source_context_only", 0)} / unresolved '
        f'{statuses.get("unresolved", 0)}；manual_ownership_correspondence 累计 {ROUND8_TOTAL_ROUTES} 条路由（卡级 35 + 路由级 171）。',
        f'交集 cohort 带局部锚点的卡由 {ROUND8_PRIOR_ANCHOR_CARDS} 增至 {both["local_anchor_cards"]} 张；MASS 372 张中 {mass["local_anchor_cards"]} 张、',
        f'复合类型 170 张中 {composite["local_anchor_cards"]} 张维持前轮锚点。三组整效果契约仍全部开放。', '',
        '## 与前轮一致的边界', '',
        '116 张逐卡局部复核、两条主归因、3,251 张初始化观察、IMPLICIT 两份契约沿用前轮产物与结论；',
        f'同形双候选批收官后，逐效果实例归属（交集未锚定路由 {both["unanchored_source_routes"]} 条）转入开放式归因；',
        '同 span 已绑事实旁的 deferred_callback_reference 行（全表 18 处，如 D93130021.1）按账本逐行计，随开放式归因统一处置；',
        f'字段证明判据只取 Lua 侧（target 回调内动态 SetProperty(EFFECT_FLAG_CARD_TARGET)/SelectTarget 且注册观察不含该 flag 位；'
        f'观察为空者维持 unresolved）：本轮 {checks["dynamic_property_unobserved_fields"]} 条——17151328 .0/.1、67038874.0、93130021.0；'
        '19025379 .0/.1 的观察位系回调匹配继承 e1 flag、true 值保留；legacy 文本原子仅入 legacy_removal_atoms 对照栏；',
        '完整字段证明、helper 参数／闭包／标签／延迟注册与个案 C 终审仍开放。', '',
        '## 验证', '',
        '本轮全部四阶段派生在主目录与 repeat 目录完整重跑，'
        f'{checks["repeated_artifacts"]} 份关键产物逐字节一致（determinism.json）；',
        f'{chain} 共 {len(checks["baseline_artifacts_checked"])} 版前序 manifest 逐件复核未变，生产文件与冻结快照一致，'
        f'{checks["tests_run"]} 项测试通过。',
        '验收状态：**草稿：同形双候选批残差归零，DESTROY 未闭合，整体未验收**。', '']
    (out / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    return summary
