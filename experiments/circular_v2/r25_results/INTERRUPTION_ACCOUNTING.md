# INTERRUPTION_ACCOUNTING

## 计数规则（从 V2 脚本/效果抽出，不按文本关键字）

- 去除 `removal`：细分为 `destroy/banish/send_grave/to_hand/to_deck/control_change/other_leave`；记录 target zone/scope/count、是否 targeting、是否一次性清场。
- 刨坟 `grave_banish`：目标为对手墓地时单独计数；连续墓地封锁归 `lock`，不混入阻抗。
- 擦 `erase`：场上卡效果无效化（`EFFECT_DISABLE` / `EFFECT_DISABLE_EFFECT` / `NegateRelatedChain` 等），保留目标、持续期间、离场重置。
- 康 `negate`：`activate/effect/summon` 三模式；scope `monster/spell/trap/spell_trap/omni`；`hard` 仅当同一效果附带 `Destroy` 或 `Remove`，否则 `soft`；弹回/送墓/控制权转移另记录在 `attached_processing`。
- 一个独立阻抗行为 = 1 unit；一个效果影响多张卡 = 1 unit；同一实体可同时贡献多个不同效果的阻抗。
- 削手、封锁、保护、回收、特殊胜利、烧血单独成列，不折算成阻抗次数。

## 全池提取统计（`v2_scan_summary.json` / `semantic_audit.json`）

- 扫描 13,227 张（13,224 V2 + 3 raw fallback），15.249 s，867.4 张/s。
- 有 caps 10,127；含阻抗 3,146；negate 644；removal 2,268；erase 213；grave_banish 93；discard 300；lock 1,744；protection 1,769；recovery 5,547；direct_win 18；burn 754。
- removal 子类：destroy 1,230 / send_grave 173 / banish 261 / to_hand 246 / to_deck 111 / other_leave 95。
- negate：mode activate 387 / effect 236 / summon 87；scope spell 59 / omni 333 / monster 237 / spell_trap 37 / trap 44；hard 460 / soft 250。
- lock 子类：special_summon 922 / attack 343 / activate 317 等。
- protection 子类：target 321 / battle_target 192 / immune_effect 253 / destroy_replacement 239 / indestructible_battle 573 / leave_replacement 271 / indestructible_effect 456。
- recovery 子类：revive_gy 2,030 / search_deck 2,251 / draw 805 / recover_lp 268。

## 关键案例（避免重复计数）

- `88021907` 拉普拉斯：一次超量召唤后同一效果按存在类别随机削 1 手 + 选怪 + 选魔陷送墓；V2 抽出 1 个 removal（`target_scope=multi, target_count=3`）+ 1 个独立 discard（`random, count=1`），不是“3 次阻抗”，也不是“1 次阻抗 + 1 次阻抗”。
- `13203964` 驱动龙：一次破坏对手全部怪兽 = 1 removal（`scope=all`），不是每个怪 1 次。
- `24092792` 狂奏：一次发动 = 1 erase + 1 次墓地复活/特殊召唤（recovery），保护是另一个被动 cap；不能合并成“2 康”。
- `59581480` 狄娜：e3 随机除外对手 1 手牌到结束阶段 = 1 discard（`temporary_banish`），不是场上去除；脚本里自身换位/回收不算对手阻抗。
- `13597785` 卢西娜 / `85976588` 福尔图娜：对对手怪/魔陷弹回手牌 = removal `to_hand`；`85976588` 目标范围是 `either ONFIELD`，不是单方。
- `64211118` + `92422871`：642 e2 送 924 到墓地，924 在墓地发动 S/T 发动无效（soft）；642 自己的 `negate effect monster` 是战斗阶段条件效果，作为额外条件能力单列，不与 924 合并成“1 次万能康”。

## 虚拟案例与约束结果

- A–T 穷举验证通过；E（万能康 + 削 1 + 墓地封锁）= 1 阻抗 + 削手 + 封锁，不是 2 或 3 阻抗。
- 斩机共享约束：`independent_effect_units=6, co_usable=6, temporal=6, opponent_realized=6, resolved=6`（假设对手事件 2 monster/1 spell/1 trap；详见 `zhanji_constraints.py`）。
- 反例：若一个效果同时无效并破坏、再削 1 手，仍只计 1 阻抗 + 1 削手；若清场会摧毁自己其他阻抗源，`temporal` 模式只保留剩余可结算动作。
