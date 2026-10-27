# 完整性缺口总账实现附约（待交付复核）

冻结的 §五.1 分类规则、义务 JSON 和 schema 原件逐字保存在
`completeness_contract/`，以 manifest.json 锚定；不改已批准规则，不改 v8。
本附约明确生产装配的新增证据字段，随本阶段交付送审，不替代独立验收。

- `node_ledger` 每行增 `rule_id=primary_class` 与解码后的 `function`。
  分类与义务仍由冻结目录确定；动态/未知身份保留开放义务。
- 每脚本增加 `/source`、`node_kind=SourceRef`、
  `primary_class=lua_to_v2_fidelity`、`O-FIDELITY` 一行。
  该义务已在冻结目录中，原 schema 未给它明确行分支；此处将未证保真
  逐脚本列账，禁止仅在 run 注记而遗漏 backlog。无 SourceRef 的小型夹具
  也记同样的虚拟版本义务；正式全池均回查实际 `/source`。
- `EffectRecord` 增 `source_candidates` 和原样 `unexplained`。
  候选要求同脚本、同 span、完整创建表达式相同；多候选仍不作唯一身份
  证明。`view` 按源 JSON 原类型保留，不转字符串。clone_of 保留源字符串
  或 null，不冒充已解析 RFC6901 指针。创建候选/记录关系在 matrix 独立
  列表穷举，计数单位分别陈述。
- 唯有 O-ACTION 可引用既有 v8 动作。representation.key 是完整引用数组，
  每引用固定 path/site/atom_type/function/script_sha256/relation=action；
  同 site 的全部实际视图均保留。SendtoHand 可有一个或两个既有视图，
  不凭方法名生成不存在的 SEARCH。结构义务仍列缺口，不凭源指针销账。
- `coverage_matrix.totals` 保持原 8 键；SourceRef 通过 by_class 独立计数，
  不混入 12 类非调用结构节点。by_rule 值固定 `{calls: int}`。
  `reconciliation` 增 creation_candidates/effect_source_relations；
  wired_v8_sites 单位固定为唯一 `(path,site)`，全池为 20,161；
  wired_v8_view_records 另列视图记录数 23,162，二者分别独立重算。
  声明对账补收 attrs 实有的 SetLabel/SetLabelObject 同名源调用，仍不把
  同名调用当作 Effect 身份证明。未匹配位置截断可经主账全量恢复。
- `source_manifest.json` 穷举每脚本 path/kind/status/Lua SHA/原始 V2 JSON
  SHA，绑定压缩包版本、冻结规则文件和本次生产模块 SHA；库符号及受影响卡
  路径映射同列。依赖是否闭合依旧由对应 O-DEP 缺口表达，不因解析到库文件
  就认为已翻译。所有 Lua→V2 保真义务保持开放。
  library_symbols 为 `symbol: [候选库路径]`，保留跨库同名定义，不覆盖候选。
  对有 O-DEP 的普通 Name 调用按完整名称查候选，静态字段调用按词法限定名
  查候选（aux 仅作 Auxiliary 的词法别名）；不能证明唯一绑定时仍保留路径。
  library_dependency_candidates 按脚本列出 `{ptr,symbol,library_paths,status,
  obligation_id,gap_id}`，status 固定 unproven，指回主账已有的开放 O-DEP。
  lib_deps 与 library_open_dependencies 为上述候选路径的并集。库节点本身
  的候选边一并保留，可追查跨库开放依赖，不宣称依赖闭包已经证明。
- `artifact_manifest.json` 绑定主账、matrix、per_card、backlog 和 source_manifest
  五件 SHA；run.fidelity_evidence 引用两个清单及其 SHA，明确它们只证明版本
  与产物完整性，不证明转换保真。run 顶层仍为原 16 键；时间/路径为环境字段，
  其余稳定字段双跑一致。artifact 清单所列五件及清单自身双跑逐字节相同。
  两份 run 均须先独立核对全部字段、键序、精确类型与绑定值，再比较稳定
  字段。started_at/db/out 必须是非空字符串，wall_seconds 为非 bool 的
  有限非负数，环境字段仅允许值不同，不允许缺席或类型错误。
  fidelity_evidence 恰为 source-manifest、artifact-manifest 两项；每项固定
  name/artifact/sha256/scope 四键及顺序，前三项绑定各自清单，scope 固定为
  生产器现有的两条版本/完整性范围声明，不接受空证据、扩展键或保真升级。
- backlog 按 `(kind,id)` 排序，17 个稳定缺口桶覆盖所有开放义务；每条义务
  实例 ID、源位置和 gap_id 在主账完整保留。source_ptrs 仅显示前 20 项，
  positions_more 等于剩余义务实例数；distinct_cards 按完整路径集计算。
  `call_sites` 沿用冻结键名，单位是开放义务实例，包含非调用/版本义务，
  不是唯一调用点数。逐卡 gaps 同样穷举全部实例，不计为唯一语义缺陷数。
- audit_failed 卡整卡零行、计数不提交，gap ID 用 SHA256 路径派生，禁止
  Python 进程随机 hash；run 单列 exit=1。独立核验器拒收含 audit_failed
  的验收候选，即使执行器已成功交付故障记录；exit=0 不等于翻译完成。

核验器独立重扫源树，使用冻结规则的独立副本重判分类，逐节点按精确 JSON
类型复算引用及状态，再独立折叠 per_card、matrix、backlog、run。核验器
不导入生产代码。源清单的原始 JSON SHA 对账可发现删掉 return 后两套
walker 仍一致的陈旧版本问题；没有将版本一致当成 Lua→V2 语义等价证明。

主账逐行顶层及全部嵌套对象、per_card、backlog、coverage_matrix 均核对
构造序，先保留类型和值判据，再逐层检查键序。主账中源样保存的 handlers、
view、unexplained 按原始源 JSON 的键序回放。source_manifest 的脚本记录
及候选依赖条目同样检查键序；其顶层及按符号/文件名索引的映射未另设固定
顶层序，仍按已有 SHA 与源/目标对应判据核对，不借此放宽主账字段合同。
