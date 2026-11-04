"""Human report with attribution and field verification kept distinct."""
import collections
import json
from ..common import csv_out, dumps
from .prepare import read_csv


LABELS = {
    'pool_missing_script': '同 ID 脚本缺失（卡池问题）',
    'trigger_or_reference_emitted_as_action': '触发／回指语境产出动作',
    'destruction_history_or_trigger_reference': '历史筛选／战斗结果／触发回指',
    'protection_emitted_as_action': '保护语境产出动作',
    'destruction_replacement': '破坏替代规则', 'automatic_self_destroy_rule': '自动自毁规则',
    'automatic_destroy_rule_other_target': '其他对象上的自动破坏规则',
    'card_name_mention_emitted_as_action': '卡名／字段名中的“破坏”',
    'lua_indirect_destroy': '同版 helper 间接处理路径',
    'battle_destroy_destination_redirect': '战斗破坏后的去向重定向',
    'destroy_redirect_and_trigger': '去向重定向与触发并存',
    'response_condition_not_destroy_action': '对方破坏效果的响应条件',
    'response_condition_and_protection_not_destroy_action': '响应条件与保护并存',
    'attack_target_restriction_not_destroy_action': '攻击对象限制',
    'shared_engine_hook_unresolved': '共享库／引擎桥接未证明',
    'text_script_action_disagreement': '文本主动破坏与脚本不一致，原因未定',
    'text_DESTROY_MASS_coexists': '文本以 DESTROY_MASS 表达',
    'text_composite_negate_destroy': '文本以复合无效后破坏表达',
    'cost_destroy_path': '显式破坏代价路径', 'mixed_cost_and_effect_destroy': '破坏代价与效果路径并存',
    'non_operation_or_unbound_destroy': '非 operation 或未绑定处理路径',
    'operation_destroy_without_exact_text_type': '有 operation 调用，文本类型／效果对应待定',
    'both_present_fields_require_binding': '双方命中，仍须字段及效果对应核验'}


def render(base, out):
    summary = json.loads((out / 'destroy-summary.json').read_text(encoding='utf-8'))
    cases = read_csv(out / 'differences.csv')
    lines = ['# DESTROY 语义归因：首轮证据稿', '',
             '**整体仍未验收。** 本轮处理 3,375 个卡 ID，保留首版原始集合，不更改生产 parser/scorer 或分数。',
             '逐卡主归因、候选字段比较、已复核的局部字段、完整效果等价是不同层次；本稿不把它们混成“已解决”。', '',
             f'基线：`{base.as_posix()}`。原 36 份产物保持不变；本轮输出在 `{out.as_posix()}`。',
             '3,375 张冻结解析器重放全部与首版逐卡实例 SHA256 一致；另补 163 张 bare 构造点观察，仍全部一致。', '',
             '## 仅文本：720 张', '',
             '124 张同 ID 脚本缺失单列卡池问题，不判 C。其余 596 张均已保存子句、注册代码、调用路径与主归因。',
             '其中 594 张有子句／结构层的归因，2 张主归因尚未闭合；594 不代表字段等价、helper 求值或迁移已验收。', '',
             '| 主归因 | 卡数 |', '| --- | ---: |']
    for row in summary['attributions']:
        if row['cohort'] == 'text_only_raw':
            lines.append(f'| {LABELS.get(row["reason"], row["reason"])} | {row["cards"]} |')
    lines += ['', '两条重点未决：', '',
              '- **1340142 异响鸣之神奏-星光天魔**：文本明确“无效并破坏”；脚本 s.disop 有 NegateSummon 和移除指示物，破坏路径未证明。不能由此认定文本错误。',
              '- **33407125 白银之迷宫城**：utility.lua 的 Auxiliary.LabrynthDestroyOp 有按该卡号查询玩家效果后 Destroy 的实现；调用桥接未证明，不能把“找到定义”当作已绑定执行。', '',
              '## 仅 Lua：676 张', '', '| 主归因／表示差异 | 卡数 |', '| --- | ---: |']
    for row in summary['attributions']:
        if row['cohort'] == 'lua_only_raw':
            lines.append(f'| {LABELS.get(row["reason"], row["reason"])} | {row["cards"]} |')
    lines += ['', 'DESTROY_MASS／复合类型共现只是表示差异证据，仍需逐效果对应。14 个代价路径及 1 个混合案例按 Destroy 的 reason 实参区分，未用函数槽位名称替代 reason。',
              '116 张 operation 调用尚未完成与当前文本类型的语义对应；它们不是已确认的文本漏判。', '',
              '## 双方都有：1,979 张', '',
              f'全部建立字段审计行。本轮总计 {summary["field_audit_rows"]:,} 行，覆盖目标所有者、数量族、范围／过滤器、取对象、行、是否自身、效果归属、事件／频次。',
              f'其中候选配对比较 {summary["field_comparisons"]:,} 行；无安全配对及缺输入另列，不填默认等价。',
              f'交集组有 {summary["candidate_field_conflict_cards_by_cohort"]["both"]} 张出现候选字段不一致；效果对应尚未证明时，它们只能算待核候选，不能作为已确认错误数。', '',
              '已逐项复核 7 张卡的 13 条局部字段记录（pair-reviews.csv）：', '',
              '- **5318639 旋风**：旧动作 owner=OPPONENT、is_targeting=False、scope=CHAIN_REFERENCE；Lua 明确双方场上、CARD_TARGET 和魔法／陷阱过滤。旧动作槽位与效果级 TARGETS_HOW 元数据必须分开检查消费端。',
              '- **43898403 双龙卷**：旧数量=1、上下界槽位均为 0；Lua 选择 1–2 张，再过滤仍关联的对象。规则上界与期望评分值不能互换。',
              '- **4206964 落穴**：一个文本组对应通常召唤、反转召唤两个克隆效果，共享一处 Destroy 源调用；不能按效果编号强行一一 join，也不能把两条路径当成两次执行。',
              '- **66788016 地割／97169186 地碎**：Lua 分别使用最小 ATK／最大 DEF 筛选及并列处理；旧 scope 只有 MONSTER，未完整表达选择规则。',
              '- **56120475 炸裂装甲**：通过 GetAttacker → SetTargetCard → GetFirstTarget 绑定，不能因没有 SelectTarget 就丢掉取对象证据。',
              '- **12580477 雷击**：文本为 DESTROY_MASS、quantity=3；Lua 为对方怪兽区动态全组，3 不是规则固定数量。', '',
              '上述均为局部字段证明，未宣布任何整卡、整效果或整类完全等价。', '',
              '## helper、控制流与证据边界', '',
              '三份公共库的 V2 effects 表均为空；helper 内建效果动作仍在函数体。本轮补充同版 CreateEffect/Set*/RegisterEffect 源码索引，重用接收者和嵌套闭包无法证明时保留缺口。',
              '库内记录是“helper 编写的生成效果候选”，不是已经实例化或执行的效果。条件分支、循环、Clone、注册与调用引用保留，参数绑定及 early return 语义未完整求值。',
              f'共有 {summary["source_fact_rows"]} 条源调用／效果归属路径记录；同一物理调用可对应多个槽位、克隆或候选路径，**该数字不是去重源调用数或执行次数**。原始 2,938 个 Duel.Destroy 源调用数字不变。',
              f'未闭合回调条目 {summary["callback_gaps"]} 条；未定位构造身份的文本来源 {summary["unresolved_text_origins"]} 项均为 DESTROY_MASS，精确 DESTROY 来源未决 {summary["unresolved_exact_DESTROY_origins"]} 项。', '',
              '## IMPLICIT_ZONE_OPERATION 拆分', '',
              '| 契约 ID | 行／身份 | payload | 实例 |', '| --- | --- | --- | ---: |',
              '| DECLARATION_ZONE | row0 / action | zone, has_all | 1,796 |',
              '| EFFECT_OPPONENT_CHOICE | row1 / meta | zones, is_mandatory | 56 |', '',
              '两份契约使用完整 old_type/contract_id 回链，全部 1,852 个实例独立归属；6 个卡 ID 同时存在两个契约，没有按卡合并。',
              '声明契约由 ACC 的 declaration_payload(row0) 消费，整卡存在 ON_ACTIVATION_CONDITIONAL 时会被门控；效果契约尚未找到专用 payload 消费者，通用读取不推断为命中。',
              '旧名称同时被 _METADATA_TYPES 排除动作视图，即使声明实例 is_meta=False；这与显式声明读取是两条不同消费路径。',
              '效果契约的 is_mandatory 是“前 50 字包含必须”的文本启发，不能直接映射为 SetType 强制触发。两份 Lua 字段对应仍未审定，也未改生产名称或默认值。', '',
              '## 验证与剩余闸门', '',
              'verification.json 记录基线哈希、逐卡重放、分组闭合、每卡八类字段覆盖、源 API 证据回查、拆分契约和测试结果。',
              'unresolved.csv 单列未闭合事项，包括两条文本主归因、116 张 Lua 对应、交集的效果／字段绑定、helper 参数、生成效果及未完成的整效果契约。',
              '本轮未把任何缺证项判 C；整效果等价值留空。原计划其余类型的扩展仍以 DESTROY 闭合为前置。', '']
    (out / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    pending = []
    for row in cases:
        if row['primary_reason'] == 'pool_missing_script':
            continue
        pending.append({'card_id': row['card_id'], 'cohort': row['raw_cohort'],
                        'issue': 'whole_effect_contract_not_established', 'status': 'unresolved',
                        'current_primary_reason': row['primary_reason'], 'evidence_ref': row['evidence_ref']})
    csv_out(out / 'unresolved.csv', pending, list(pending[0]))
