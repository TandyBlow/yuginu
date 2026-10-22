"""Human report that separates main causes, local correspondence and acceptance."""
import json


def render(base, prior, out):
    summary = json.loads((out / 'summary.json').read_text(encoding='utf-8'))
    implicit = json.loads((out / 'implicit-lua-summary.json').read_text(encoding='utf-8'))
    scopes = summary['scope_counts']
    lines = ['# DESTROY 第二轮语义归因：草稿，仍未闭合', '',
        '复用已独立复核的两版冻结产物。本轮只增加审计工具和派生产物，未修改生产 parser/scorer，也未迁移评分。', '',
        '## 两条主归因', '',
        '`1340142` 的主归因已落实为冻结脚本与文本的规则差异。文本第三效果写了破坏；原 `s.disop` 只有召唤无效与指示物取除。',
        '同哈希引擎中，以真实固有特殊召唤进入窗口，原条件和目标检查均通过，指示物从 3 减到 0；怪兽以 `REASON_RULE=1024` 进入墓地，破坏原因位为 false。',
        '实验副本仅增加显式 `Destroy`，相同输入得到原因值 65、破坏原因位 true。实验副本独立保存，未写回源包。',
        '这支持退出该旧破坏子句的评分输入；本轮将其记录为个案迁移建议，尚不以单个场景代替完整发动、次数或其他字段的验收，也未直接完成 C 类终审。', '',
        '`33407125` 的主归因已落实为跨卡 operation 调用同版公共 helper。全包共有三处入口：`32785578`、`5380979`、`92714517`。',
        '入口进入 `Auxiliary.LabrynthDestroyOp`，再查找玩家的 33407125 效果标记；迷宫城自身以 FZONE、玩家目标及次数键提供该标记。',
        'helper 检查陷阱的卡组字段、发动方式、状态、可选卡和玩家选择后，从双方场上选择 1 张并破坏，再消耗次数。不能将其伪造为迷宫城自身的 operation。',
        '原 Lua 场景中，有标记且接受追加时命中破坏，迷宫城仍留场；没有标记或拒绝追加均不破坏。这里直接调用外部卡的原 operation，未穷举正常发动资格和所有陷阱。', '',
        '详细来源、调用参数、限制及反例见 [main-cause-resolutions.json](main-cause-resolutions.json)、[native-results.json](native-results.json)。', '',
        '## 116 张逐卡局部复核', '',
        '全部逐卡对照了冻结原文、解析后的子句、Destroy 所在源函数及源效果记录，结果为：', '']
    labels = {'local_clause_correspondence_reviewed': '103 张：源函数与解析子句存在局部对应',
              'raw_clause_correspondence_parsed_ownership_missing': '10 张：原文有对应子句，解析子句遗漏，需保留原文锚点',
              'script_branch_not_explicit_in_text': '2 张：脚本分支未在原文明确写出（4266839、42868711）',
              'delegated_option_not_ordinary_destroy_clause': '1 张：委托选择另一卡的效果（54289683）'}
    lines += ['- ' + labels[k] + '。' for k in labels]
    lines += ['', '这些是子句／源函数对应结果，不等于生成效果已实例化或字段契约已验收。特别保留了 REASON_RULE、REASON_REPLACE、延迟破坏、素材赋予、双方关联离场、重复传播及可选分支。',
        '`613013` 的效果类型带素材赋予语义；`47295267` 的 GetHandler 必须结合生成效果的注册目标理解；`48183890` 的可选子句被解析成另一 effect_id；均不能按卡号或 Stringid 序号直接判同。',
        '见 [review116.csv](review116.csv)；完整原脚本、文本 trace、源调用和原生初始化效果保留在 `review116-dossiers.jsonl.gz`。', '',
        '## 逐效果与字段清单', '',
        '| 范围 | 卡数 | 有局部对应锚点的卡 | 仍需处理 |', '| --- | ---: | ---: | --- |']
    for key, label in [('text_DESTROY_MASS_coexists', '仅 Lua：MASS'),
                       ('text_composite_negate_destroy', '仅 Lua：复合类型'),
                       ('both_present_fields_require_binding', '交集')]:
        row = scopes[key]
        lines.append(f'| {label} | {row["cards"]} | {row["local_anchor_cards"]} | 全部仍需完整字段／效果验收；其中 {row["cards"]-row["local_anchor_cards"]} 张尚无本轮局部锚点 |')
    lines += ['', f'本轮 {summary["binding_rows"]:,} 条源路由保留逐效果登记；{summary["field_proof_rows"]:,} 行新字段证明分别记录八类字段。第一轮 39,096 行候选比较继续作为不可变输入。',
        '局部自动锚点只接受严格的无效成功守卫与事件组对应，或无额外过滤、无组修改的完整怪兽集合；其余单一候选也明确标为候选，未据唯一数量直接判等价。',
        '字段表区分选择上限、实际破坏数与评分估计；保留过滤、排除、分支、循环、短路前件及先前 return。未求解早退，也未将这些源码点无条件计分。',
        '见 [bindings.csv](bindings.csv)、[field-proofs.csv](field-proofs.csv)、[routes.csv](routes.csv)、[scope-ledger.csv](scope-ledger.csv)。', '',
        '## 原 Lua 初始化观察', '',
        '3,251 张有脚本卡均在同哈希 DLL、冻结 CDB 和原始 ZIP 下完成 initial_effect 观察，0 加载错误。另 124 张缺脚本继续单列。',
        '记录原生创建、Clone、Set*、注册对象及最终回调身份，并保留同名回调对应多个效果的全部候选。创建但未注册、返回闭包和运行时才生成的效果仍分别留账。',
        '初始化没有启动 duel 或主动执行 operation。它证明此初始化输入下的效果装配，不能证明场上效果已生效、条件已经通过、延迟回调已执行或 helper 参数语义全部闭合。',
        '3,251 张初始化已完整重跑，压缩产物逐字节哈希一致。见 `assembly.jsonl.gz` 与 verification / determinism。', '',
        '## IMPLICIT_ZONE_OPERATION', '',
        f'两份契约继续独立：声明侧 1,796 实例，选择者元数据 56 实例；逐实例保留 Lua 来源目录，共 {implicit["source_selector_facts"]:,} 条选择相关源码事实。',
        '声明侧的整卡区域关键词不能证明任何一个效果的发动前提。元数据侧须分开选择者、所选集合的控制者／区域、数量、处理阶段、可取消分支和攻击目标选择规则。',
        '`57902193` 由对方选择自己墓地的卡；`74191942` 先由自己选择五张，再由对方选择一张。选择者与集合所有者不能共用一个 opponent 字段。',
        '`73640163` 的“对方”是触发事件的原因玩家，目标由 tp 选择，不应把该子句当成对方选择。攻击目标转交则另走 EFFECT_PATRICIAN_OF_DARKNESS，发动可选性与选择是否必须也不能共用 SetType 判断。',
        '完成 8 项局部源码复核；整体 Lua 对应仍待审定，不作整类 C 判定。见 [implicit-lua-contracts.csv](implicit-lua-contracts.csv)、[implicit-lua-reviews.csv](implicit-lua-reviews.csv)、[implicit-lua-instances.csv](implicit-lua-instances.csv)。', '',
        '## 验证与剩余闸门', '',
        '验证结果见 [verification.json](verification.json)；冻结输入、原 36 份和首轮 27 份产物、生产文件及本轮重复生成结果逐项核对。',
        'DESTROY 仍未闭合，整体未验收。两条主归因已解决；116 张局部对应已逐卡留证，但运行时归属和完整字段仍开放。MASS、复合类型和交集仍有未绑定项、helper／闭包／标签与控制流缺口，IMPLICIT 两份 Lua 契约也未终审。',
        '继续逐效果完成这些缺口和个案 C 终审，之后才能扩展其他类型。未将任何未知项改为 C，未恢复文本规则以维持旧分数。', '']
    (out / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
