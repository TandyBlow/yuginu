"""Human-readable progress with explicit acceptance blockers."""
import collections
import csv
import json
from .common import write_json


def write_report(out, summary):
    load = lambda name: json.loads((out / name).read_text(encoding='utf-8'))
    manifest, text, code = load('manifest.json'), load('text-summary.json'), load('code-summary.json')
    lua = load('lua-summary.json') if (out / 'lua-summary.json').exists() else {}
    raw = list(csv.DictReader((out / 'destroy-raw-differences.csv').open(encoding='utf-8', newline='')))
    raw_counts = dict(collections.Counter(r['side'] for r in raw))
    summary['destroy_raw_comparison'] = raw_counts
    write_json(out / 'contract-summary.json', summary)
    lines = [
        '# 原子契约 v2：全池扫描首版（草稿）', '',
        '状态：输入已冻结，全池文本三行扫描已执行；Lua 源调用盘点和 DESTROY 原始差集已生成。',
        '尚未完成逐卡语义归因、字段等价核验、helper 求值、全类型 Lua 对账及逐项 C 裁决，不能验收。', '',
        f'冻结提交：`{manifest["head"]}`；冻结时 dirty 文件 {manifest["dirty_files"]} 个（含当时已创建的审计工具），详见 dirty-files.csv 和补丁。',
        f'运行目录：`{out.as_posix()}`。输入文件、命令、Python/依赖及哈希见 manifest.json / frozen-files.csv。', '',
        '## 口径', '',
        '正式文本输入为冻结的根目录 cards.cdb；另一份 scorer/cards.cdb 单独按 datas/texts 逐 ID 对比。',
        '逐个 datas.id 调用冻结的 _load_card，不使用会解析别名且复用缓存对象的 get_all_cards。',
        '卡池不按名称或别名合并。先保存 segment_card 前原文，再读取 row=0 声明、row=1 主效果、row=2 灵摆。',
        '实例唯一键为 (card_id,row,ordinal)，不去重；重复效果与零基值元数据保留。',
        'action/meta 严格依据实例 is_meta，不把声明行的零基值实例自动归为 meta。',
        '正/零/负仅依据 base_value 符号；正基值不等于实际评分贡献。', '',
        '## 实测结果', '',
        '| 指标 | 数量 |', '| --- | ---: |',
        *[f'| {key} | {value} |' for key, value in [
            ('文本卡 ID', manifest['alignment']['text_cards']),
            ('脚本卡 ID', manifest['alignment']['script_cards']),
            ('ID 交集', manifest['alignment'].get('both', 0)),
            ('仅文本 ID', manifest['alignment'].get('text_only', 0)),
            ('解析成功卡', text['parsed_cards']), ('解析异常卡', text['error_cards']),
            ('无原子卡', text['empty_cards']), ('含警告卡', text['warning_cards']),
            ('实例', summary['instances']), ('正基值实例', summary['positive_instances']),
            ('零基值实例', summary['zero_instances']), ('负基值实例', summary['negative_instances']),
            ('观测 action 类型', summary['observed_action_types']),
            ('观测 meta 类型', summary['observed_meta_types']),
            ('观测类型去重总数', summary['observed_types']), ('代码候选与观测并集', summary['types'])]], '',
        f'逐行实例数：`{text["rows"]}`；扫描耗时 {text["seconds"]} 秒，worker={text["workers"]}。',
        f'分类冲突：`{summary["kind_conflicts"]}`。',
        'IMPLICIT_ZONE_OPERATION 在声明行有 1,796 个 action 实例，payload 为 zone/has_all；',
        '在效果行有 56 个 meta 实例，payload 为 zones/is_mandatory，受 OPPONENT_CHOOSES 门控。',
        '同名承载了两个不同契约，主表保留 action|meta，不能合并字段含义。证据见 _declaration.py:285 和 _semantic_atoms.py:33。',
        f'零频候选类型：{len(summary["zero_frequency_types"])} 个，逐项见 type-changes.csv。', '',
        '09-30 的 pool_dump.txt 可复核 203 action + 117 meta、270,466 实例，其中 meta 216,334。',
        '它是 ROW_MAIN 且使用 get_all_cards 别名解析的历史口径；逐类型清单见 historical-types.csv。',
        '_pool_dump_hpc.txt 同为 320 类型、meta 216,334，但 action 多 111 个，总实例 270,577。',
        '本轮以所有存储 ID、所有三行和代码有限候选并集为准；候选枚举含可能被过滤或不可达分支。',
        '旧 _pool_dump.txt 仅主效果行、缺卡 ID，不能证明它与上述历史总数来自同一批运行。', '',
        '## 字段与代码引用的证据边界', '',
        f'字段表 {summary["field_rows"]} 行，AST 引用 {code["refs"]} 条，调用点 {code["call_sites"]} 条。',
        '默认值、构造赋值、可能覆写、实测值域与频次分别保存；完整值域见 field-values.jsonl.gz。',
        '属性读取是候选：同名属性可能属于其他数据类；generic_consumer_refs 不代表所有原子类型均实际命中。',
        'typed_helper_read 的类型参数比字面量键证据强；literal_key_candidate 仍须核实所在分支。',
        'call-sites.csv 是静态调用点；resolved-call-edges.csv / consumer-chains.csv 补充含导入及包重导出的候选 helper 链。',
        '动态调用、方法对象、变量遮蔽和运行时分支未完全证明；静态可达不代表全池实际命中。',
        f'动态生产点/工厂引用 {code["dynamic_producers"]} 处；详见 code-refs.csv 的 unresolved 项。',
        '元数据嵌套 payload 已无损保存在实例和值域，但其字段级 Lua 对应和细粒度消费链尚未审定。', '',
        '## Lua 与 DESTROY', '',
        f'Lua 源调用 {lua.get("source_calls", "未执行")} 个；仅扫描 top_body/functions，避免 op_info/派生视图重复计数。',
        f'Duel.Destroy 源调用 {lua.get("destroy_source_calls", "未执行")} 个；卡候选 {lua.get("destroy_direct_candidate_cards", "未执行")} 个。',
        f'原始集合比较：`{raw_counts}`。',
        '这些是精确文本 DESTROY 与原始 Duel.Destroy 的集合关系；DESTROY_MASS 单列，不能混称同义集合。',
        'destroy-evidence.csv 保留函数、JSON 路径、span、参数、槽位和本地候选调用链；A/B route 只表示取证路径。',
        '所有 grade 暂空，Lua 已确认卡数及语义差集留空，不能用 0 冒充已经审定不存在。',
        'SetCategory/SetOperationInfo 是声明；Duel 调用也不代表已执行。cost/operation、注册、Clone、条件分支仍须核实。',
        '原始差集每卡已留账；缺脚本只归为身份/卡池问题，其他差异保留 unresolved，不推断为文本错误。',
        '09-30 两份历史 dump 均已复现卡名 join 的 2,520/2,655/1,889/631/766；见 historical-summary.json 和逐名明细。',
        '旧 dump 缺 card ID、仅 ROW_MAIN；卡名集合复现不代表当前全行 ID 集合或字段等价已闭合。', '',
        '## 裁决与后续闸门', '',
        '沿用用户提出的方向：确认 Lua 无对应的旧语义退出评分；有可证新语义则换定义，不为保分回补文本。',
        '当前只记录裁决候选；MENTIONS_CARD_NAME / TIMING_WORD / MANDATORY / CHAIN 不预先判成 C。',
        'decisions.csv 的 decision 留空，表示尚待证据裁决；生产 parser/scorer 和分数基线没有本轮新增改动。',
        '先补齐 DESTROY 的 helper、归属和字段核验并完成双向归因，再扩到其余类型。',
        '任何 unresolved、未追完消费链或缺最终 C 裁决均阻止正式验收。', '',
        '## 产物', '',
        '- atom-contract.csv：每类型一行，尚未审定的 Lua 数字和 grade 留空。',
        '- fields.csv / field-values.jsonl.gz / code-refs.csv / call-sites.csv：字段、值域、候选生产与消费点。',
        '- card-alignment.csv / cdb-differences.csv：ID、别名、名称冲突、双库差异。',
        '- raw-text.jsonl.gz / instances.jsonl.gz / card-results.jsonl.gz / parse-errors.jsonl：原始观测与错误。',
        '- lua-calls.jsonl.gz / destroy-evidence.csv / destroy-raw-differences.csv：源调用与原始对账。',
        '- decisions.csv / type-changes.csv / verification.json：裁决草案、类型变化与机械校验。',
        '']
    (out / 'report.md').write_text('\n'.join(lines), encoding='utf-8')
    changes = []
    observed = set(summary['observed_without_static_producer'])
    for t in sorted(summary['zero_frequency_types']):
        changes.append({'type': t, 'change': 'code_candidate_zero_frequency',
                        'explanation': 'Finite AST candidate; not observed across stored IDs and all three rows.'})
    for t in sorted(observed):
        changes.append({'type': t, 'change': 'observed_without_resolved_static_producer',
                        'explanation': 'Instance observed; dynamic producer mapping remains unresolved.'})
    for t in summary['historical_not_observed']:
        changes.append({'type': t, 'change': 'historical_main_type_not_observed_now',
                        'explanation': 'Observed in frozen 09-30 pool_dump.txt ROW_MAIN; not in current all-row stored-ID scan; attribution pending.'})
    for t in summary['newly_observed_vs_history']:
        rows = summary['observed_rows'][t]
        reason = ('Current row 0 declarations were absent from the historical ROW_MAIN dump.' if rows == [0]
                  else 'Current rows=' + str(rows) + '; compare frozen code and historical main-only scope.')
        changes.append({'type': t, 'change': 'current_observed_not_in_historical_main_dump',
                        'explanation': reason + ' See frequency-strata.csv and code-refs.csv.'})
    csv_out = __import__('tools.atom_contract.common', fromlist=['csv_out']).csv_out
    csv_out(out / 'type-changes.csv', changes, ['type', 'change', 'explanation'])
