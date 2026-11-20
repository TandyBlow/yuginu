# 完整性审计产物 schema 规约 v2（§五.1 整改：合同统一，可机械判定）

约束形式：每产物固定键集（R=必填/O=可选）、类型（b=bool,i=int≥0,f=float,
s=非空str,p=RFC6901指针,n=null）、枚举、排序与闭合断言。verifier 逐条判；
bool/int/float 混用、漏/多键、未知冒充不适用均拒收。键序=构造序。

## node_ledger.jsonl（主键 (path,ptr) 字典序）

公共 R 键：`path` s、`ptr` p、`source_sha256` 64hex、`span` i|null、
`lua_line` s|null、`identity`、`evidence_req`、`primary_class`、`roles`
[s] 非空、`obligations` [O-*] 非空、`translation` [义务实例]。

分支合同（按 node_kind 唯一解释）：

- **调用行**（node_kind ∈ {Call,Invoke}）：R `callee` {form ∈ {field,name,
  chained_call,dynindex,other}, receiver_lexical s|null, method s|null}；
  identity.status ∈ {proven,unproven}；object_type ∈ {Duel,Card,Effect,
  Group,Auxiliary,null}（proven 必非 null；status=proven∧object_type=
  Auxiliary 仅 proven_aux 输入）；primary_class ∈ 21 类调用枚举（即
  obligations.rule_to_obligations 键减 noncall_structure/effect_record/
  lua_to_v2_fidelity）。
- **非调用行**（其余 node_kind）：R `callee` {form: "noncall",
  receiver_lexical: null, method: null}；identity.status="not_applicable"
  （identity 枚举加第三值），object_type=null，candidates=[]；
  primary_class="noncall_structure"；obligations=["O-REPR-STRUCT"]。
- **EffectRecord 行**（node_kind=EffectRecord）：callee 同非调用形态；
  primary_class="effect_record"；obligations=["O-REG"]；R 另有 `origin`
  ∈ {create,clone}、`clone_of` p|null（clone 时必非空）、`creation_ptr` p、
  `register_ptrs` [p]（可空数组）、`attrs` [{set s, role s, span i,
  args_ptr p}]、`handlers` {role s: fn s}、`view` s|null。

义务实例（translation 数组元素，长度=去重义务数，每义务恰一实例）：
R `id`（派生规则=path#ptr#O-TYPE[#role]，行内唯一；持久化该派生值）；
R `status` ∈ {translated,gap,not_applicable,unproven}；R `representation`
{kind,artifact,key}|null（status=translated 时必非 null 且 artifact≠
node_ledger——反自引；not_applicable 时 representation=null 但 R `basis`
s）；R `evidence_kind` ∈ {source_pointer,output_record,external_evidence}；
R `deps` [实例 id]（仅同卡）；R `gap_id` s|null（status∈{gap,unproven}
必非空）。

闭合：每行 obligations 数=translation 数；identity.status=unproven ⇒
"O-IDENT"∈obligations（契约由 check_fixtures.contract 同式复算锁定）；
needs_review ⇒ "O-UNCLASSIFIED-GAP"∈obligations；全件 (path,ptr) 唯一
有序。

## coverage_matrix.json（顶层键集固定 6）

R `schema`="completeness-matrix-v1"；R `totals` {call_nodes,noncall_nodes,
effect_records,effect_records_create,effect_records_clone,scripts,cards,
libs}（i）；R `by_class` {21 类: {rows,calls,cards}}（缺类=0）；
R `by_rule` {rule_key s: {calls}}；R `reconciliation` {wired_tree_calls,
wired_v8_sites,wired_delta,wired_delta_explained [p],decl_source_vs_attrs
[{set,source,attrs,matched,unmatched_source,unmatched_attrs,
unmatched_source_positions [p]≤40,positions_more i}],lifecycle_same_name
[{method,total,by_identity_status {proven,unproven}}],gap_ledger_vs_scan
{v8_unsupported,scan_nonwired_duel,delta,delta_positions [p]}}；
R `residue` {count i,assertion "count==0"}；O `notes` [s]。

## per_card.jsonl（主键 path 字典序；13,224 行=全部请求脚本含库）

R `path` s；R `source_kind` ∈ {card,lib}；R `accounting_status` ∈
{complete,incomplete}；R `translation_status` ∈ {closed,gap_listed,
audit_failed}；R `obligations_total` i（≥0；零节点脚本=0）；R
`obligations_open` i（status∈{gap,unproven} 实例数）；R `class_counts`
{类: i}（Σ=该卡 node_ledger 行数，零节点卡={}）；R `gaps` [{gap_id s,
obligation O-*, ptr p|null, reason s}]——穷举全部 status∈{gap,unproven}
实例（ptr=null 仅 audit_failed 尾行）；closed ⇔ obligations_open=0 ∧
gaps=[]；gap_listed ⇔ gaps 非空；R `lib_deps` [s]（缺失即拒收）；
R `converter_status` ∈ {complete,partial}（仅参照）。

**故障卡合同（audit_failed）**：实现异常不是语义缺口——node_ledger 允许
止于失败 ptr（后继行缺席），accounting_status=incomplete，per_card.gaps
恰含一条 {gap_id: "G-audit-<path 哈希>", obligation: "O-REPR-STRUCT",
ptr: 失败位置|null, reason: 清洗后异常摘要}；其已入账行遵循同一行 schema；
audit_failed 卡不计入 closed/gap_listed 折叠断言，由 run.counts.audit_failed
分列。

## backlog.json（顶层键集固定 3）

R `schema`="completeness-backlog-v1"；R `items` [{id s(G-*), kind ∈
{action_family,field,dependency,helper,dynamic,declaration,needs_review,
identity_unproven}, title s, obligation O-*, call_sites i≥1, cards i≥1,
source_ptrs [p]≤20, positions_more i, proposal s, priority_basis s}]
按 (kind,id) 序；R `totals` {items,call_sites,distinct_cards}（=items
折叠）。闭合：全部 status∈{gap,unproven} 实例按 (kind,规则) 聚合后与
items 一致（verifier 折叠比对；unproven 实例必须出现，不因未决而免账）。

## run.json（顶层键集固定 16，R 全部必填）

1 `schema`="completeness-run-v1"；2 `started_at` s；3 `wall_seconds` i|f
（非 bool）；4 `db` s；5 `out` s；6 `cards` [i]|null；7 `inputs` {
script_zip_sha256, v8_artifacts{atoms,gaps,guards,coverage,run},
taxonomy_sha256, obligations_sha256, schema_spec_sha256, scripts,
db_script_count}（SHA 均 64hex）；8 `counts` {cards,closed,gap_listed,
audit_failed}（和=cards）；9 `exit_code` ∈ {0,1,2}；10 `residue_count` i
（非 0 必须 exit 2）；11 `accounting_complete_cards` i；12
`fidelity_evidence` [{name s, artifact s|null, sha256 64hex|null,
scope s}]——为空时恰一元素 {name:"none", artifact:null, sha256:null,
scope:<理由 s>}；13 `node_ledger_sha256` 64hex；14 `matrix_sha256` 64hex；
15 `obligations_version` s；16 `git_head` s。exit_code：0=审计执行且总账
交付（gap_listed 正常）；1=存在 audit_failed；2=闸门/分类表漂移/产物
不合约（零新产物）。

## 输入证据清单（verifier 输入契约）

DB meta.build_complete=1、build_zip_hash=run.inputs 记录一致；
v2_script 全集 path+sha256 与产物行 source_sha256 对账（删源负例必红）；
node_ledger 请求 path ⊆ DB；零原子/零行脚本照常入 per_card（闭合计入）；
库依赖 path 必须在 DB。
