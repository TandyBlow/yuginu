# ENGINE_STATE_INVENTORY —— ocgcore 状态清单与可复制性审计

审计对象：上游 `Fluorohydride/ygopro-core` commit `2032a6a02596258a55408bb28d0446deef034295` + Lua 5.4.6 + R17 arena 补丁（`experiments/circular_v2/r17/native/patched/`）。代码现状为最高事实源；字段来自 `duel.h`、`field.h`、`card.h`、`effect.h`、`group.h`、`interpreter.h`、`ocgapi.cpp`、`mtrandom.h`、`r17_arena.cpp`、`r17_state.cpp`。

## 1. 全局/静态状态（不在单个 duel 内）

| 位置 | 内容 | 可复制性/风险 | R17 处理 |
|---|---|---|---|
| `ocgapi.cpp` | `static script_reader sreader`, `card_reader creader`, `message_handler mhandler` | DLL 全局，多个 live Core 会互相覆盖；不属于 duel 状态，必须按引擎重新安装 | `activate_core(core)` 按 DLL `_name` 在每次 EngineState 操作前重装回调 |
| `ocgapi.cpp` | `static byte buffer[0x100000]`（默认 script reader 用） | 全局缓冲；本项目都通过 Python loader，不走默认 reader | 未纳入 checkpoint；保持只读/不使用 |
| `ocgapi.cpp` | `static std::set<duel*> duel_set` | 引擎生命周期登记，不是游戏状态 | `create_duel_arena/end_duel` 注册/注销；不影响回滚 |
| `field.cpp` | `field_used_count[32]` | 常量查找表 | 只读，不需复制 |
| `r17_arena.cpp` | arena 表（固定 32）、thread_local active arena、host aligned 表（固定 64） | per-thread/per-DLL 注册；arena id 是外部句柄 | 每个 Runner 持有 arena id；close 时销毁；统计暴露 host_fallbacks/over_aligned |
| Python `Core` | ctypes callback 对象、`_CARD_CACHE`（全局只读卡数据缓存）、loader/buffers/logs/errors | Python 对象；callback 生命周期必须覆盖 native 调用 | `activate_core` 保活；checkpoint 捕获 logs/errors/buffers 长度与 Python 侧列表 |
| Python `Corpus` | DLL 路径/SHA、CDB、script.zip、V2 sqlite、脚本缓存 | 只读共享；不属于 duel 状态 | 共享实例降低初始化；不写入 checkpoint |
| Lua 注册表/全局 | `SM`（含 `SM.dyn/playeff/flags/blocked/serial2`）、`c###` 卡表、`utility/procedure/constant`、coroutine、userdata | Lua 堆分配全部走 arena；地址在回滚时恢复 | arena 脏页回滚恢复 Lua 堆/栈/registry；native digest 覆盖栈/params/coroutines，但 **不含 SM 表内容**（已知缺口） |

## 2. Per-duel 状态结构

### 2.1 `duel`
- `strbuffer[256]`、`rng_version`、`interpreter* lua`、`field* game_field`、`mtrandom random`（`std::mt19937` + seed）；`message_buffer`；容器：`cards`、`assumes`、`groups`、`sgroups`、`effects`、`uncopy`；`duel_set` 外部登记。
- digest 覆盖：rng_version、rng state_hash（不改状态复制 16 个输出）、strbuffer、message_buffer、cards/effects/groups/sgroups 全量内容（section 7/8/9）、assumes/uncopy 计数、Lua 摘要、returns、field/processor/chain/events 等。

### 2.2 `field`
- `player_info player[2]`：lp、start_count、draw_count、used/disabled_location、extra_p_count、szone_size、9 个 `card_vector` 列表（mzone/szone/main/grave/hand/remove/extra/tag_*）。顺序敏感（卡组顶/底、洗牌）。
- `field_info infos`：card_id/field_id/copy_id/turn_id/turn_id_by_player/phase/turn_player/priorities/can_shuffle。
- `field_effect effects`：aura/ignition/activate/trigger_o/trigger_f/quick_o/quick_f/continuous effect_container，indexer，oath，pheff/cheff/rechargeable/spsummon_count_eff，disable_check_list/set，grant_effect。effect_indexer 存 multimap 迭代器，深拷贝需重建；arena 地址恢复天然有效。
- `processor core`：units/subunits（`processor_unit` 含 `peffect/ptarget` 及 `ptr1..4` 标签复用指针）、reserved unit、select/attackable card vectors、events（point/instant/queue/delayed/full/used/single/solving/sub_solving）、chain arrays/lists、delayed quick、card_set/effect_set/effect 集合、map/unordered 容器（readjust_map、unique_cards、effect_count_*、spsummon_once_map、xmaterial_lst）、大量标量（phase/win/summon/attack/battle/counters/hints 等）。
- `returns`（union 返回缓冲）、`nil_event`、`temp_card`。
- digest 覆盖 section 1/2/3/4/5/6/12/13；pointer 字段通过 card/effect/group 注册表校验后哈希（非注册指针哈希原始地址，不解引用）。

### 2.3 `card` / `card_state`
- `card_data data`（code/alias/setcode[16]/type/level/attribute/race/atk/def/lscale/rscale/link_marker）。
- `previous/temp/current/spsummon` 四个 `card_state`（含 code/code2/setcode/type/level/rank/link/scale/attr/race/atk/def/base_atk/base_def/controler/location/sequence/position/reason/reason_card/reason_effect/reason_player/pzone）。
- `query_cache`（可重建；不属于逻辑状态但会随内存恢复）；owner/summon_player/summon_info/status/sendto_param/release/sum/position/spsummon/to_field_param；计数（attack_announce/direct_attackable/announce/attacked/attack_all/attack_controler）；cardid/fieldid/fieldid_r/activate_count_id/turnid/turn_counter/unique_*；spsummon_code/counter/assume_*；`equiping_target/pre_equip_target/overlay_target`；`relations/counters/indestructable_effects/announced_cards/attacked_cards/battled_cards`；`equiping_cards/material_cards/effect_target_owner/effect_target_cards/xyz_materials`；6 个 effect_container + indexer + relate_effect + immune_effect + initial/owning_effect。
- 风险：原始指针集合与关系 map；arena 保留地址；深拷贝需重建所有指针/索引；哈希已做 card 注册表校验。

### 2.4 `effect` / `group`
- effect：ref_handle（Lua registry 引用）、pduel/owner/handler/effect_owner、code/id/type/range/count_limit/reset/status/flag/hint_timing/card_type/active_*、active_handler/last_handler、label vector/label_object、6 个函数 ref（condition/cost/target/value/operation）、required_handorset_effects、object_type 等。
- group：ref_handle、is_readonly、pduel、`card_set container`、`it` 迭代器、`is_iterator_dirty`。
- 风险：`group::it` 迭代器与 effect_indexer 迭代器指向容器节点内存；arena 回滚保持同一地址，因此有效；任何“复制到新地址”的深拷贝都必须重建迭代器/索引，否则悬空。

### 2.5 `interpreter`（Lua VM）
- 字段：pduel、msgbuf[64]、lua_state、current_state、params/resumes（`list<pair<lua_param, LuaParamType>>`，union ptr/integer，含 CARD/GROUP/EFFECT/STRING/FUNCTION/INT/BOOLEAN/INDEX）、coroutines（`unordered_map<int32_t, pair<lua_State*, int32_t>>`）、no_action/call_depth/enable_unsafe_feature。
- 内存分配：`luaL_newstate` 通过 `r17_lua_alloc_get()` 使用 arena allocator；Lua 堆、栈、registry、coroutine 栈、userdata 全部在 arena 内。restore 把脏页恢复到原虚拟地址，因此 `lua_State*`/`card*`/`group*`/`effect*` 指针地址仍有效；这是不做 Lua VM 克隆即可安全回滚的关键。
- 风险：params 的 union 需按 type 解引用；native digest 已使用注册表校验；Lua 全局 `SM` 表未纳入 native digest；停止 GC（`duel_lua_gc(0)`）是可选优化，GC 开启路径也通过验证。

### 2.6 Python 侧状态（与 native checkpoint 同步）
- `ArenaSession._capture/_apply`：responses/events/messages/raw_batches 长度、message_count/raw_batch_count、chain_active、prompt_count、`_snap2_cache`、serial、core.logs/errors/buffers 长度、loaded_scripts/script_records 长度、fallback_scripts、extras。
- `ArenaRunner`：`RunnerCheckpoint` 另存 `ev`、`state`（copy）、actions 长度、decision_count、last_retry；`EngineState` 存 history 长度。
- 不属于 checkpoint：Corpus、全局 `_CARD_CACHE`（只读）、Python 模块缓存、arena 句柄本身（由 Runner 生命周期管理）。

## 3. 可复制性逐项判定

| 状态类别 | 是否在 arena 内 | 方案 C 回滚覆盖 | 深拷贝(B)难度 |
|---|---|---|---|
| C++ 堆（new/delete 全部重载） | 是 | 脏页+元数据 | 需逐对象图遍历（含 STL 内部指针） |
| Lua 堆/栈/registry/coroutine | 是（allocator hook） | 脏页 | 需克隆整个 Lua VM（5.4.6 无 API） |
| C++ 全局回调/静态 buffer/duel_set | 否（DLL 全局） | 不需回滚；需按 DLL 安装 | 共享只读/外部重建 |
| OS 句柄/文件/sqlite/脚本 zip | 外部共享 | 只读，不需复制 | 引用计数即可 |
| `query_cache` / 迭代器 / indexer | 是 | 地址恢复后有效 | 必须重建，否则悬空 |
| SM Lua hook 表 | 是（Lua 堆） | 回滚覆盖 | Lua VM 克隆问题 |
| Windows 进程 fork/COW | 无 | 未实现（本机无 WSL/Docker；RtlCloneUserProcess 未验证/不安全） | — |

## 4. Native digest（`duel_query_state`，136 字节）

- 头：magic `0x52313753` + version 1；16×uint64 sections（section 14 为前 14 节总哈希）。
- 分节：0 rng/strbuffer/message_buffer；1 field_info；2/3 players；4 field_effects；5 processor scalars；6 processor events/chains；7 cards；8 effects；9 groups/sgroups；10 Lua 状态摘要（top/params/resumes/coroutines/rawlen）；11 returns；12 assumes/uncopy/temp_card/nil_event；13 temp_var/win；14 total。
- 安全措施：card/effect/group 指针先查注册表（d->cards/d->effects/d->groups/sgroups），未注册指针只哈希地址不解引用；`processor_unit::ptarget` 按类型/注册表安全处理；`duel_query_state_mask` 与 `duel_probe_units` 为诊断导出。
- 缺口：不含 Lua `SM.dyn/flags/blocked/playeff` 内容；不同隐藏手牌/卡组在 perfect_info 下计入摘要（public_info 不使用 native digest 路径）。

## 5. 验证覆盖矩阵（A–O）

- A 两子不同动作 / B 100 步 / C 父子兄弟隔离 / D 不同顺序 / E 删除子状态 / F 嵌套：`run_branches`（arena 与 original 两套 + cross-backend 视图）、`run_long_branch`（2×101 步）。
- G 中链：`run_mid_chain`（honest_damage_step，chain_active 分支/恢复）。
- H 代价支付与触发窗：`honest_damage_step`、R13 `wuzhi_r13_d` 差分。
- I 战斗/伤害步：R16 25 V2 战斗场景（攻击/伤害/贯穿/多次攻击/效果伤害/LP 恢复/战斗破坏触发等）。
- J 跨回合效果：`two_full_turns_real_draw`（Lua+分支长程）、真实 40 卡多回合前缀。
- K RNG/洗牌/弃牌/卡组顺序：`diff_walk` 真实 40 卡双向（含 draw/shuffle/move）、state_hash 与 mtrandom::state_hash。
- L 灵摆/同调/XYZ/连接：`pendulum_xyz_synchro_link_setup` + 真实 40 卡额外卡组 70 脚本加载。
- M 控制权转移：`wuzhi_r13_d`（紫炎转移控制）、真实 40 卡 rollout。
- N 对手响应/干扰：3 青眼 vs 否定攻击 universal/interference 场景、R16 25 场景中的对手政策。
- O 恢复随机续走：10,200 次 restore fuzz（5 状态）。
- 说明：部分类别为 setup/局部 rollout 级别，不等价于穷举所有卡牌脚本组合；真实 40 卡完整斩杀尚未发现（见 ROUND17_REPORT）。

## 6. 已修复的状态相关缺陷

1. arena free-list 复用未更新 `user_size`，Realloc 截断导致 Lua "control structure too long"（已修并 smoke 验证）。
2. 跨 Core DLL 全局回调冲突（已用 `activate_core` 修复，分支套件全绿）。
3. `hash_processor_scalars` 把 `PROCESSOR_MOVETOFIELD` 的 `ptarget`（card*）当 group* 解引用，真实 40 卡 `SELECT_PLACE` 状态访问违例 `0x22D455B`（已用注册表校验修复，real40 digest/search 回归测试）。
4. `duel_query_state` 的 `hash_processor_scalars` 子掩码曾缺少返回路径告警（已修，完整 mask 返回）。
5. Lua `params`/chain/event 指针哈希统一走注册表保护，避免悬空/类型误判。
