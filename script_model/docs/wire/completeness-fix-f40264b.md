# f40264b 独立复核四组整改记录（已验收）

状态：`8a817e8` 独立验收通过，原候选 `f40264b` 的 R1–R4 全部闭合，
缺口总账及实现附约已接受并收口。见[关闭记录](completeness-closeout.md)。
本次通过不表示全卡 Lua→原子翻译已完成。

## 四组整改

| 复核项 | 修复与专门判据 |
|---|---|
| R1 库依赖 | 从有 O-DEP 的全部静态可命名源调用查库符号候选，纳入普通 Name 与限定名，不依赖 helper_call 分类。符号索引保留全部候选库路径；候选边携带源指针、未证明状态和已有 O-DEP 实例/gap 引用。核验器独立扫描源调用、重建符号候选并比对映射。 |
| R2 统计单位 | wired_v8_sites 固定计唯一 `(path,site)`；wired_v8_view_records 单列视图记录。一个 SendtoHand site、两个视图的夹具分别对生产与独立实现断言 1/1/2/0，避免共享错误口径。 |
| R3 两份 run | 各自完整验证固定键集/顺序、精确类型、环境字段、证据对象和本目录产物绑定，再比较稳定字段。证据固定两项、各四键；名称、清单、SHA 和范围声明均校验，空数组不能绕过循环。环境值可不同，存在性和类型不可豁免。 |
| R4 字段顺序 | 保留类型/值判据，对原始对象逐层检查键序。覆盖主账顶层、callee、identity、translation、representation、完整引用、attrs，并对 per_card、matrix、backlog 采用同类检查。错件重签 SHA 后仍由顺序判据拒收。 |

R1 不证明调用身份，也不翻译 helper。GetID 与跨库同名目标的候选均保持
unproven，现有主账 O-DEP 缺口继续开放。library_symbols 值改为候选路径
数组；新增 library_dependency_candidates 使候选能回查至源调用和缺口。
库节点本身的候选关系同样保存，可沿图追查受影响卡。具体字段、顺序及
未另设固定顶层序的源清单映射范围见[实现附约](completeness-implementation-contract.md)。

## 本轮全池结果

- 1,965 张调用 GetID 的卡均关联 utility.lua 候选；原先漏映射的 730 张
  全部补齐，剩余漏映射为 0。统一候选索引同时补收 bit.* 等限定名调用，
  全池 1,340 件脚本的候选库路径集合发生变化，未将候选升级为绑定证明。
- wired_tree_calls=20,165，wired_v8_sites=20,161，wired_delta=4；
  wired_v8_view_records=23,162，位置与视图记录分别独立重算。
- 全池 13,224 件、1,212,575 行通过独立回放；
  closed/gap_listed/audit_failed 仍为 0/13,224/0。
- 主账逐字节保持原 SHA
  `83c2502983c9cbfeed6bc1ef07a8b2eef7743c903b071089c589de23b53d8ae8`；
  原有动作、分类与缺口义务不改，库关联与统计产物按整改重新导出。

## 验证与复现

- 完整测试集 **402 项通过**，原生 Python exit=0。新增 R1/R2 五项测试、
  R3/R4 六项测试；后六项含 85 个逐字段、逐副本与键序负例子项。
  另保留原有 17 个重签 SHA 的语义负例。
- 复核原始 counterexamples.py 复制至本轮目录重放：7 个必拒错件全部
  拒收，拒收信息对应证据合同、第二跑环境或主账键序。原报告未定为问题
  的 source_manifest 顶层扩展键探针保持原边界，不充作本轮拒收成果。
- GetID 最小正例修复；删掉 per_card 与源清单映射后重签 SHA，核验器
  从源调用独立重算而拒收。仅删候选证据亦拒收；跨库同名定义仍保留两个
  未证明候选。
- 使用现库与独立复核已 fresh 重建的库分别经真实 CLI 导出。先重验
  13,224 件 path/kind/status/Lua SHA/原始 V2 JSON 逐件相同，再对照输出；
  五件核心产物及 artifact_manifest 全部逐字节一致，run 稳定字段一致。
  转换器未变，本轮未冒充再次执行 Lua→V2 全量转换。
- 33 个相关 Python 文件编译通过，最大 191 行；既有 38 件冻结锚、
  v8 五件及 §五.1 九件批准材料 SHA 保持不变。

本地新产物：`script_model/_out/completeness_fix_f40264b/`；fresh 对照：
`script_model/_out/completeness_fix_f40264b_repeat/`。原候选产物与原独立
复核目录保留。本轮证据：`review_outputs/completeness-f40264b-fix/`，
包括原错件重放、402 项原生测试日志、730 张卡位置清单及全池核验报告。

```powershell
.venv-scriptmodel/Scripts/python.exe -m script_model.cli wire-completeness --out script_model/_out/completeness_fix_f40264b --lua-zip D:/software/MDPro3/Data/script.zip
.venv-scriptmodel/Scripts/python.exe -m script_model.cli wire-completeness --db review_outputs/completeness-independent-f40264b/fresh.sqlite3 --out script_model/_out/completeness_fix_f40264b_repeat --lua-zip D:/software/MDPro3/Data/script.zip
.venv-scriptmodel/Scripts/python.exe script_model/docs/wire/verify_completeness.py --out script_model/_out/completeness_fix_f40264b --db script_model/_out/v2.sqlite3 --lua-zip D:/software/MDPro3/Data/script.zip --repeat script_model/_out/completeness_fix_f40264b_repeat
.venv-scriptmodel/Scripts/python.exe -m unittest discover -s script_model/wire/tests -t . -q
```

本总账阶段已验收归档；后续按 backlog 逐族另立补齐计划并送审。
