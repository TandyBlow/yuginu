"""_patterns — 由 scope_extractor.py 拆出"""


RACE_PATTERNS = [
    r'([\u4e00-\u9fff]+)族',                              # 中文：雷族/龙族/战士族
    r'([A-Z][a-z]+(?:-Type)?)',                             # 英文：Dragon/Thunder/Warrior
    r'([\u30a0-\u30ff]+)族',                               # 日文：ドラゴン族
]


ATTRIBUTE_PATTERNS = [
    r'([光暗地水炎风神])属性',                              # 中文：光属性
    r'(LIGHT|DARK|EARTH|WATER|FIRE|WIND|DIVINE)',          # 英文
    r'(光|闇|地|水|炎|風|神)属性',                          # 日文
]


LEVEL_PATTERNS = [
    r'等级(\d+)',                                          # 中文
    r'[Ll]evel\s*(\d+)',                                   # 英文
    r'レベル(\d+)',                                        # 日文
]


ARCHETYPE_PATTERNS = [
    r'「([^」]+)」',                                        # 中文：字段名在「」中
    r'"([^"]+)"',                                         # 英文
    r'「([^」]+)」',                                        # 日文
]

# === P35新增：Scope 提取正则（供 extract_scopes_from_part 逐类型提取使用）===


ABILITY_PATTERNS = [
    r'(?<=族)(调整|二重|灵魂|反转|卡通|同盟)',   # 紧接"族"后的能力标签（如"战士族调整"）
    r'(调整|二重|灵魂|反转|卡通|同盟)(?:怪兽|调整)', # 独立出现（如"调整怪兽"）
    r'^(调整|二重|灵魂|反转|卡通|同盟)$',    # 独立词（边界情况）
]


CARD_TYPE_PATTERNS = [
    r'(魔法·陷阱卡|魔法卡|陷阱卡|怪兽卡|怪兽)',
]


MONSTER_CARD_TYPE_PATTERNS = [
    r'(融合怪兽|同调怪兽|超量怪兽|链接怪兽|仪式怪兽|通常怪兽|效果怪兽)',
]


SUMMON_TYPE_PATTERNS = [
    r'(特殊召唤的怪兽|通常召唤的怪兽)',
]


BATTLE_POSITION_PATTERNS = [
    r'里侧守备表示',      # 最窄→优先检测
    r'表侧守备表示',
    r'表侧攻击表示',
    r'守备表示',          # 宽泛→回退
    r'攻击表示',          # 最宽→最后检测
]


CONTROL_PATTERNS = [
    r'(自己场上|对方场上|自己场上的|对方场上的)',
]


COMPOSITE_SCOPE_PATTERN = r'([·\u30fb].+?)怪兽'


_QUANTITY_PREFIX_CHARS = set('只张枚个匹器株团群块片类种')
