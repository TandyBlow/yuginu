# Lua V2 语义支持审计（全卡池 + 16 问）

数据源：`D:/others/yuginu/script_model/_out/v2.sqlite3`（只读）与 `cards.cdb`。
统计结果：`experiments/circular_v2/r12_results/v2_audit.json`；复现命令：
`python -m experiments.circular_v2.r12.v2_audit`。

## 0. 规模与解析完整度

- V2 build meta：`build_zip_hash=daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef`，
  files=13224（13221 张卡 + 3 个库文件），ok=13224，fail=0，wall_seconds=98.75，workers=8。
- `v2_script` 状态：card complete 13145，card partial 76，lib complete 3；
  complete 比例 13148/13224 = 99.43%；partial 76/13221 = 0.57%。
- 卡表 `cards.cdb` 共 14810 行，V2 覆盖 13221 张卡脚本（89.27%）；
  差集 1589 行没有对应的 `script/c<id>.lua`（无脚本/无 V2 文档）。
- 全池解析标记：`unexplained` 合计 76（76 张卡，每张 1 个），
  `rt_det` 合计 286906（meta 记录 287847），出现在 12973/13221 张卡（98.1%）。
- 我们的通用 V2 提取器全池构建：13221 卡，38453 个 effect，137508 个 requirement，
  82845 个 provision，0 构建错误，约 26–34 秒；索引约 197MB（`r12_cache/index_v2.sqlite3`）。
- 结构化打散：handler 数：operation 23000、target 20880、condition 13749、cost 5523、value 4386；
  effect kind：single 9342、trigger_optional 6641、activate 5199、field 4694、ignition 4623、
  continuous 2932、quick 2104、trigger_forced 1976、other 923、quick_forced 19。

## 1. 分类结论

1. **完整 V2 表达式（结构可直接程序化读取）**：13145 张 complete 卡脚本（99.43%），
   38453 个 effect 均能定位到 `effect_id`、`span`、handler 引用；其中 23000 个 effect 有
   operation handler，13749 个有 condition，5523 个有 cost，20880 个有 target。
2. **结构保存但无充分语义解释**：14784 个 predicate goal 尚未语义化（numeric_check 6474、
   location_count 5319、event_reason 1414、chain_check 521、player_affected 450、chain_info 290 等）；
   10917 个 `passive_effect` 只保留原始 `EFFECT_*` 码；923 个 effect 的 kind 为 other；
   130 张卡在索引中没有任何 effect。
3. **可由通用静态分析恢复**：handler 触发事件/条件/目标/代价块，
   22906 个 event requirement、41014 个 self_location、3332 个 trap_ready、5803 个 cost，
   35244 个非空 filter（abilities 18497、faceup 16003、setcards 11877、type_groups 11471、
   race_groups 5100、attr_groups 2199、codes 2131）。
4. **必须运行期/引擎判定**：12973/13221 张卡含 `rt_det>0`（286906 个节点）；
   动态连锁对象绑定、数值/位置统计、条件可行性、实际合法发动与结算结果
   不能仅靠静态 V2 保证，需 `ocgcore` 验证。
5. **不支持/缺失**：76 张 partial 脚本（76 个 unexplained 节点）；
   76 张卡可能缺部分 handler 语义；1589 张无 V2 脚本卡；无 target 绑定/连锁对象语义的 effect 仍按近似处理。

## 2. 16 个具体问题

1. **发动条件（activation conditions）**
   - 13749 个 condition handler 被提取；requirement 分布：`exists_card` 45783、
     `self_location` 41014、`event` 22906、`numeric_check` 6474、`cost` 5803、
     `location_count` 5319、`phase` 3646、`trap_ready` 3332、`event_reason` 1414 等。
   - 例子：魔女的一击 `36458063` e1 span4：`EVENT_SUMMON_NEGATED`，
     `condition1` 中 `rp==1-tp` → requirement actor=`opponent`；
     条件 `Duel.IsExistingMatchingCard(..., tp,0,HAND+ONFIELD,1)` →
     `exists_card(owner=opponent, locations=HAND,ONFIELD)`。
2. **代价（costs）**
   - 5523 个 cost handler；5803 个 `kind=cost` requirement：
     banish_self 1139、release 1092、banish 816、send_to_grave 721、discard 694、
     send_self_to_grave 660、pay_lp 559、return_to_deck 109、change_position 13。
   - 例子：神之宣告 `41420027` e1 span4 的 cost handler span32 → `cost=pay_lp`；
     e4 span20 cost handler span48 → `cost=pay_lp`。
3. **触发时点/事件（trigger timing/events）**
   - 22906 个 event requirement；Top event：EVENT_FREE_CHAIN 5608、
     EVENT_SPSUMMON_SUCCESS 2337、EVENT_SUMMON_SUCCESS 1337、EVENT_TO_GRAVE 1258、
     EVENT_CHAINING 985、EVENT_PHASE+PHASE_END 880、EVENT_DESTROYED 617、
     EVENT_ATTACK_ANNOUNCE 476、EVENT_PHASE+PHASE_STANDBY 415。
   - 例子：魔女的一击 e1 SetCode `EVENT_SUMMON_NEGATED`；e2 Clone 改
     `EVENT_SPSUMMON_NEGATED`；e3 用 `EVENT_CUSTOM+36458063`，
     依赖 `global_check` 的 `RaiseEvent` 映射到 `EVENT_CHAIN_NEGATED`。
4. **操作（operation）**
   - 25470 个 operation provision atom，Top：special_summon 7339、to_hand 3570、
     destroy 3354、send_to_grave 1741、search 1655、banish 1183、damage 969、
     draw 949、to_deck 920、equip 715、change_position 686、set_szone 370、
     overlay 347、release 323、control_change 170、control_swap 22。
   - 例子：魔女的一击 e1 span42 `Duel.Destroy` → op=destroy；
     神之宣告 e1 span41 `Duel.Destroy`；e4 span59 `Duel.Destroy`。
5. **持有者/控制者/持有位置（owner/controller/holder）**
   - 组解析提取 owner：exists_card 中 self 32887、opponent 12413、unknown 483；
     op 的 target 带 `owner`/`controller`/`locations`/`self_card`。
   - 例子：强制转移 `31036355` e1 span34 `Duel.SwapControl` →
     op=control_swap，controller=`swap`，及 `grant_effect` 子能力。
   - 局限：`ChainInfo` 中的动态 `re:GetHandler()` 等仍只有部分解析。
6. **受影响玩家（affected player）**
   - requirement event actor：opponent 1092、any 21486；
     provision event actor：self 35223、opponent 74、chain_disabler 1；
     player_affected predicate 450（未语义化）。
   - 例子：魔女的一击 e1 `rp==1-tp` 解析为 actor=opponent；
     神之宣告 e1 `EVENT_SUMMON` 的 actor=any（发动者由后续条件/连锁决定）。
7. **来源/目的区域（source/destination zones）**
   - self_location 41014；exists_card locations Top：MZONE 20754、GRAVE 8945、
     ONFIELD 6065、DECK 4749、HAND 4104、EXTRA 1907、REMOVED 1233、SZONE 664、
     PZONE 393、FZONE 143。
   - op 提取 `from`/`to` 与 target locations；例子：魔女一击 e1
     op destroy target `HAND,ONFIELD`；强制转移 control_swap `from=[]`, `to=swap`。
8. **属性/种族/等级/字段/卡名约束（filters）**
   - 35244 个非空 filter；键次数：abilities 18497、faceup 16003、setcards 11877、
     type_groups 11471、race_groups 5100、negated 3044、attr_groups 2199、
     codes 2131、locations 751；等级/攻击/守备数值较少（各 <=25）。
   - 例子：强制转移 e1 target_check filter 含 abilities=`IsAbleToChangeControler`；
     支援 `describe_filter` / `match_filter` 做交叉匹配。
   - 局限：数值比较（attack/defense/level 范围）只部分提取；`raw` 文本保留作后备。
9. **数量（quantity）**
   - `exists_card.min_count` 存储（`exists_min_count_gt1=1058`），
     但 numeric_check 6474 与 location_count 5319 目前只作为未验证 predicate，
     伤害/回复/抽卡/解放数量等语义未完整归一化。
   - 例子：强制转移 e1 target 的 `Duel.IsExistingMatchingCard(...,1,nil)` → min_count=1。
10. **一回合一次/卡名限制（once-per-turn/name limits）**
    - `count_limit` 12800 个 effect，`count_limit_group` 9459 个；
      原始表达式保留（例如 `29762407`、`483+EFFECT_COUNT_CODE_OATH`、`2511`）。
    - 未拆成“同回合/同卡名/誓约(Effect_COUNT_CODE_OATH)”的结构化限制；
      例子：王家的神殿 `29762407` e2 `SetCountLimit(1,29762407)`。
11. **特殊召唤与发动限制（special summon/activation restrictions）**
    - special_codes：EFFECT_CANNOT_SPECIAL_SUMMON 870、EFFECT_SPSUMMON_CONDITION 653、
      EFFECT_SPSUMMON_PROC 669、EFFECT_CANNOT_ACTIVATE 319、EFFECT_CANNOT_SUMMON 135；
      restriction `special_summon_block` 653；passive_effect 10917。
    - 例子：王家的神殿 e2 `EFFECT_TRAP_ACT_IN_SET_TURN` →
      capability trap_same_turn，scope=player；EFFECT_SPSUMMON_CONDITION →
      restriction special_summon_block（self_card）。
12. **强制与任意（mandatory vs optional）**
    - mandatory=True 18846，False 19607；kind：trigger_optional 6641 vs trigger_forced 1976；
      quick 2104 vs quick_forced 19；continuous/field 中无 choice 的 effect 推导为 mandatory。
    - 例子：魔女的一击 e1 是 optional activate（mandatory=false）；
      王家的神殿 e2 是 continuous field 无 choice → mandatory=true。
13. **连锁关系（chain relations）**
    - 事件：EVENT_CHAINING 985、EVENT_CHAIN_SOLVING 142、EVENT_CHAIN_SOLVED 100、
      EVENT_CHAIN_END 39、EVENT_CHAIN_NEGATED 26、EVENT_CHAIN_DISABLED 53；
      另有 chain_check 521、chain_info 290（未完全语义化）。
    - 例子：魔女的一击 e3 的 custom event `EVENT_CUSTOM:36458063` 通过
      `RaiseEvent` 映射到 `EVENT_CHAIN_NEGATED`，actor_slot=`CHAININFO_DISABLE_PLAYER`；
      映射表 `custom_events` 记录 raiser effect_id/span。
14. **无效发动/效果/召唤的区别（negate activation/effect/summon）**
    - capability：negate_activation 391、negate_effect 264、negate_summon 99、
      negate_related_chain 236、negate_attack 132；同时给出引擎事件
      EVENT_SUMMON_NEGATED、EVENT_SPSUMMON_NEGATED、EVENT_CHAIN_NEGATED。
    - 例子：神之宣告 e1 span40 `NegateSummon` → negate_summon(mode=summon)；
      e4 span58 `NegateActivation` → negate_activation。
    - 局限：效果发动无效 vs 效果无效在不同处理阶段由 condition/chain 信息决定，
      且光与暗之龙实测会连带无效魔女的一击的发动（静态模型原先按 E4 接受，需要引擎反例）。
15. **赋予效果/控制转移/代替（granted effects/control transfer/replacement）**
    - grant_effect 5368（手写/生成 effect 注册，grant vs self）；
      control_change 170、control_swap 22；
      passive_effect 中替代/保护类：EFFECT_LEAVE_FIELD_REDIRECT 265、
      EFFECT_DESTROY_REPLACE 239、EFFECT_IMMUNE_EFFECT 236 等，但只保存 code，未建替代关系图。
    - 例子：强制转移 e1 span34 control_swap + span39/41 grant_effect。
16. **跨回合/延迟（cross-turn/delayed）**
    - `EFFECT_FLAG_DELAY` 2533 个 effect；
      turns/trap 盖放回合信息在 route metrics 中保留（trap_ready needs_prior_turn 3332）；
      phase 事件 3646。
    - 局限：没有单独建模“下个回合/结束阶段延迟处理”的时点偏移语义，只有 flag/phase/turns 近似；
      例子：王家的神殿 e2 的 set_available + trap_same_turn 改变同一回合可发动性。

## 3. V2 对自动组卡的独立价值

- 原始 Lua 正则静态基线（`r12/raw_lua.py`）在同样 13221 张卡上得到：
  35189 effects、20581 provisions、22686 requirements、2201 个缺失 handler body；
  V2 提取器得到 38453 effects、82845 provisions、137508 requirements、0 缺失。
- 对魔女的一击同一检索配置（depth=2，预算 max_options=16 / max_providers=80 /
  max_expansions=10000 / time_limit=30）：
  B_V2 找到 5/5 个已知提供者候选且生成 162 条路线（24.3s，455MB）；
  A_raw 找到 0/5，仅 4 条路线（4.5s，137MB）；
  C_combined 因原始 Atoms 噪声预算耗尽（30s，550MB），仅 2/5。
- 结论：V2 的主要独立价值是**把脚本结构、handler 角色、事件/区域/filter/操作/代价统一成可跨卡检索的原子关系**；
  它不是完整语义/合法性证明，约有 14784 个未语义化 predicate、12973 张卡含 rt_det，
  完整卡池的“效果语义理解”仍需通用语义层 + 真实引擎验证，不能宣称 V2 自动理解全部脚本。
