"""surgery_scope_extractor.py — scope_extractor.py 函数手术(阶段1)。

extract_scope 单函数 255 行(103-357)超 200, 抽 2 个独立内聚块为顶层纯函数:
  _extract_identity_scopes(text, card)  ← SELF_ONLY/ARCHETYPE/EXACT_NAME 块(原108-152)
  _extract_extended_scopes(text)        ← LINK_STATE/SPATIAL/ZONE/SUMMON_ORIGIN/
                                          BATTLE_REFERENCE/CHAIN_REFERENCE 块(原296-352)
两块均只 append 到 primary、不读 extract_scope 其他局部变量 → 纯函数, 返回 list。
extended 块在 self_excluded 之后 extend → 与原代码一致(后段 scope 不被 self_excluded 处理)。
块内 primary.append 原样复用(primary 作函数局部), 仅加 def 头 + primary=[]/return。
倒序替换避免 slice 索引偏移。等价性由 refactor_equiv.py check 兜底。
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'parser', 'scope_extractor.py')

IDENT_START, IDENT_END = 108, 152   # SELF_ONLY/ARCHETYPE/EXACT_NAME
EXT_START, EXT_END = 296, 352        # LINK_STATE..CHAIN_REFERENCE 后段扩展

with open(SRC, encoding='utf-8') as f:
    lines = f.readlines()


def block(s, e):
    return ''.join(lines[s-1:e])


ident_body = block(IDENT_START, IDENT_END)
ext_body = block(EXT_START, EXT_END)

new_ident = ("def _extract_identity_scopes(text, card):\n"
             "    primary = []\n"
             + ident_body
             + "\n    return primary\n\n\n")
new_ext = ("def _extract_extended_scopes(text):\n"
           "    primary = []\n"
           + ext_body
           + "\n    return primary\n\n\n")

# 倒序替换(extended 行号大, 先替换避免索引偏移)
lines[EXT_START-1:EXT_END] = ['    primary.extend(_extract_extended_scopes(text))\n']
lines[IDENT_START-1:IDENT_END] = ['    primary.extend(_extract_identity_scopes(text, card))\n']

new_text = ''.join(lines).rstrip() + '\n\n\n' + new_ident + new_ext

with open(SRC, 'w', encoding='utf-8') as f:
    f.write(new_text)

print(f"surgery done: {SRC}")
print(f"  new total lines: {new_text.count(chr(10))}")
