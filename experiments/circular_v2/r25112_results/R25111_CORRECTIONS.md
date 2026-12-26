# R25.11.1 身份错误修正说明（R25111_CORRECTIONS）

## 错误事实

R25.11.1 任务书与结果生成时把两张不同的刻魔融合怪兽混为一张：

- `82135803` 刻魔 震怒之日 / Fiendsmith's Desirae
- `11464648` 刻魔 赫赫君王 / Fiendsmith's Rextremende

具体表现：

1. R25.11.1 的 `extra_pool` 缺少 `82135803`。
2. `desirae_*` 命名目标、`goal_desirae_equip` 一类目标实际指向 `11464648`。
3. `HUMAN_COMBO_ACCEPTANCE.md` 中 H3/H4/H5 使用 “desirae_equip” 名称，实际重放结束在
   `11464648 + 49867899`。
4. 旧终场探针把 `11464648` 的装备抗性、融合堆墓和送墓回收当成 “震怒之日” 的能力。

## 本地证据（`identity_audit.json`, `identity.all_ok=true`）

- `cards.cdb`
  - `82135803`: `「刻印群魔的刻魔锻冶师」＋恶魔族·光属性怪兽×2`；效果包含按装备连接怪兽
    连接值合计选场上表侧卡片无效。
  - `11464648`: `「刻魔」融合怪兽＋融合·连接怪兽`；效果包含融合召唤送墓、刻魔装备时
    不受非刻魔卡影响、送墓回收。
  - `79559912`: 恶魔族 6 阶 ×2（凯撒）。
- 本地 Lua（`script.zip` 内 `c82135803.lua` / `c11464648.lua`）
  - `82135803`: `CATEGORY_DISABLE`、`GetEquipGroup`、`IsLinkAbove(1)`；不含免疫。
  - `11464648`: `EFFECT_IMMUNE_EFFECT`、`CATEGORY_TOGRAVE`、`IsFusionSetCard(0x1b0)`；
    不含 `CATEGORY_DISABLE`。

## 本轮修正

- `r25112/constants.py` 固定额外池为
  `2463794, 49867899, 46640168, 82135803, 11464648, 79559912`，同时包含两张融合怪兽。
- `r25112/capabilities.py` 分开定义并判定：
  - 震怒之日：`desirae_field/desirae_equip_seq/desirae_equipped_any/
    desirae_negate_any/desirae_negate_two`；
  - 赫赫君王：`rextremende_field/rextremende_equipped/rextremende_immune`。
- 新增震怒之日真实引擎探针：`probe_desirae.json`、`probe_desirae_grave.json`
  （大圣棺连接值 2 可同时无效两张、镇魂棺连接值 1 只能选一张、无装备/装备被去除不可
  发动、②墓地效果资源足够/不足两种情况）。
- 新增赫赫君王真实引擎探针：`probe_rex.json`
  （取对象/不取对象抗性、装备去除后变化、融合送墓+堆墓、送墓回收、刻魔卡仍可影响）。
- 赫赫君王作为独立终场方向保留，并用 R25.11.2 真实引擎路线重新验证：
  `r25102-34c776a66c08`（hand `1000`，`rextremende_immune` /
  `protect_effect`）以及 `probe_rex.json` 的取对象抗性、非取对象抗性、装备去除
  后变化、融合送墓堆墓与送墓回收；不再以 `desirae_*` 名称指代 `11464648`。

## 结论

两张卡的身份、素材、能力标签、终场判断和中文名现已在 `r25112` 代码与结果中全部
区分；`R25.11.1` 旧结果目录保留原样作为历史记录，不再作为本轮身份依据。
