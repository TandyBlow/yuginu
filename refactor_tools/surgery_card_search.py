"""surgery_card_search.py — card_search.py 函数手术(阶段1)。

search_cards 单函数 358 行(237-594)超 200, 按 SQL 条件类别注释边界切 5 段:
  group1(253-308):  卡名/卡片类型/怪兽·魔法·陷阱子类型
  group2(310-389):  属性/种族/种族关键词/等级·阶级·LINK·灵摆刻度
  group3(391-442):  ATK/DEF/效果关键词/效果正则/素材关键词
  group4(446-486):  罕贵度/禁限状态/卡包
  group5(488-546):  特有标记位/有效果/召唤限制/category/setcode
每段抽为顶层 helper(原地 append wheres/params/joins, 签名 (wheres, params, joins, criteria))。
主函数保留 init(wheres/params/from_clause/joins/select_cols) + 5 helper 调用 + 构建 SQL + 执行。
段代码原样(4空格基础 = helper 体4空格)。倒序替换避免索引偏移。
等价性由 refactor_equiv.py check(五维/import 完整性) + search 抽查共同兜底
(refactor_equiv 不覆盖 search_cards, 需抽查补充)。
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'database', 'card_search.py')

GROUPS = [
    ('_apply_name_type_filters', 253, 308),
    ('_apply_attribute_level_filters', 310, 389),
    ('_apply_atk_effect_filters', 391, 442),
    ('_apply_rarity_pack_filters', 446, 486),
    ('_apply_flag_setcode_filters', 488, 546),
]

with open(SRC, encoding='utf-8') as f:
    lines = f.readlines()


def block(s, e):
    return ''.join(lines[s-1:e])


helpers = []
for name, s, e in GROUPS:
    body = block(s, e)
    hdr = f"def {name}(wheres, params, joins, criteria):\n"
    helpers.append(hdr + body + "\n")

# 倒序替换主函数内 5 段为调用
for name, s, e in reversed(GROUPS):
    lines[s-1:e] = [f"    {name}(wheres, params, joins, criteria)\n"]

new_text = ''.join(lines).rstrip() + '\n\n\n' + '\n\n\n'.join(helpers) + '\n'

with open(SRC, 'w', encoding='utf-8') as f:
    f.write(new_text)

print(f"surgery done: {SRC}")
print(f"  new total lines: {new_text.count(chr(10))}")
for (name, s, e), htxt in zip(GROUPS, helpers):
    print(f"  {name}: {htxt.count(chr(10))} lines")
