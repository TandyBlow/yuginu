"""
parser/regex_library.py — 三语正则库（中文/英文/日文）
从 probability_tables.py 迁移而来，属于 parser 层。
"""

import re

# ===== 中文正则库 (REGEX_ZH) =====
REGEX_ZH: dict[str, str] = {
    'DRAW': r'(?:从(?:自己)?卡组)?(?:抽|抽出|抽取)(\d+)张',
    'SEARCH': r'(?:从(?:自己)?卡组).{0,15}(?:加入手卡|加手|加入手牌|加入手中)',
    'SPECIAL_SUMMON': r'特殊召唤',
    'DESTROY': r'破坏(?!.*无效)',
    'BANISH': r'除外(?!.*无效)',
    'BANISH_FACEDOWN': r'里侧表示除外',
    'NEGATE_EFFECT': r'(?:无效|不能发动)',
    'SEND_TO_GY': r'送去墓地',
    'TRIBUTE': r'解放',
    'RETURN_HAND': r'回到手卡',
    'RETURN_DECK': r'(?:回到卡组|返回卡组)',
    'DISCARD': r'丢弃',
    'DRAW_UNTIL': r'直到手卡变成(\d+)张.*抽',
    'DRAW_DISCARD': r'抽(\d+)张.*(?:丢弃|舍弃)(\d+)张',
    'SEARCH_FROM_DECK': r'(?:从(?:自己)?卡组).{0,20}(?:加入手卡|加手|加入手牌|加入手中)',
    'SS_FROM_DECK': r'从(?:自己)?卡组.{0,20}特殊召唤',
    'SS_FROM_GY': r'从(?:自己)?墓地.{0,20}特殊召唤',
    'MILL': r'(?:从(?:自己)?卡组).{0,20}(?:送去墓地|送入墓地|送墓)',
    'NEGATE_SUMMON': r'(?:那次|这个)(?:特殊召唤|召唤)无效.{0,10}破坏',
    'LOCK_SEARCH': r'不能从卡组把卡加入手卡',
    'LOCK_SS_DECK': r'不能从卡组特殊召唤',
    'LOCK_SS_EXTRA': r'不能从额外卡组特殊召唤',
    'LOCK_SS_GY': r'不能从墓地特殊召唤',
    'TARGET_IMMUNE': r'不会成为(?:效果)?的?对象',
    'DESTROY_IMMUNE': r'不会被(?:效果)?破坏',
    'HARD_OPT': r'这个卡名的效果1回合只能使用1次',
    'HARD_OPT_PER_EFFECT': r'这个卡名的[①-⑳]+效果1回合各能使用1次',
    'QUICK_EFFECT': r'(?:对方回合也能发动|自己·对方回合)',
    'HAND_ACTIVATION': r'从手卡.{0,10}(?:丢弃|送去墓地).{0,20}才能发动',
    'COST_TRIBUTE': r'(?:把自己场上|把(?:自己|对方)场上)(\d+)只怪兽解放',
    'COST_DISCARD': r'从手卡(?:把|将)(\d+)张卡?丢弃',
    'COST_LP': r'支付(\d+)基本分',
    'COST_DETACH': r'(?:把超量素材取除|把这张卡的超量素材)',
    'CHOOSE_ONE': r'从以下效果中?(?:选择|选)(\d+)个(?:发动|适用)',
    'PASSIVE': r'(?:只要|若).{0,40}(?:存在|限)',
    'FLIP': r'^反转[：∶:]',
    'SUMMON_RULE': r'(?:才能从额外卡组特殊召唤|不能通常召唤.{0,20}必须用)',
    # P39-4/P53-FIX-4: 增加通召权文本模式
    'EXTRA_NORMAL_SUMMON': r'(?:通常召唤外加上|在通常召唤之外|可以进行\d+次通常召唤|召唤(?:手续|条件)不需要)',
    # P39-4: 代替祭品文本模式
    'TRIBUTE_SUBSTITUTE': r'(?:可以作为\d只解放的代替|当作\d只(?:的)?解放|可以(?:把|将).*作为解放的代替|不需要解放|可以作为\d只的数量解放|可以作为\d只的(?:数量)?的?(?:解放|祭品))',
    'RITUAL_CONDITION': r'「[^」]+」降临',
    'NAME_TREATED': r'(?:这张卡的卡名(?:只要在[^存]*存在)?|卡名只要在[^存]*存在)当作「([^」]+)」使用',
    'ARCHETYPE_RULE': r'(?:在)?规则上也当作「([^」]+)」卡使用',
    # 空间/区域
    'LINKED_ZONE': r'(?:作为)?这张卡所连接区(?:的(?:自己|对方)场上)?',
    'LINK_ARROW_POINTS': r'这张卡的连接端',
    'SAME_COLUMN': r'(?:和|与)这张卡相同纵列',
    'ADJACENT_ZONE': r'相邻(?:的)?区域',
    'MAIN_MONSTER_ZONE': r'(?:主要|主)怪兽(?:卡)?区域',
    'EXTRA_MONSTER_ZONE': r'额外怪兽(?:卡)?区域',
    'PENDULUM_ZONE': r'灵摆(?:卡)?区域',
    # 宣言
    'DECLARATION_CHOICE': r'宣言.{0,5}(?:卡|属性|种族|等级)',
    # 封锁双方
    'LOCK_BOTH_SS': r'双方不能把怪兽特殊召唤',
    'LOCK_BOTH_SEARCH': r'双方不能从卡组把卡加入手卡',
    # 永续攻击封锁
    'LOCK_ATTACK_WHILE_ON_FIELD': r'(?:只要|若)这张卡在场上.{0,30}不能攻击',
    # NAME_CHANGE 宣言
    'NAME_CHANGE_DECLARE': r'宣言1个.{0,10}卡名.{0,10}当作.{0,10}同名卡使用',
    # summons origin
    'RITUAL_SUMMONED': r'仪式召唤的这张卡',
    'FUSION_SUMMONED': r'融合召唤的这张卡',
    'SYNCHRO_SUMMONED': r'同调召唤的这张卡',
    'XYZ_SUMMONED': r'超量召唤的这张卡',
    'LINK_SUMMONED': r'链接召唤的这张卡',
    'NORMAL_SUMMONED': r'通常召唤的这张卡',
    'SPECIAL_SUMMONED_FROM_EXTRA': r'从额外卡组特殊召唤的这张卡',
    'SPECIAL_SUMMONED_BY_OWN_RULE': r'这个方法特殊召唤的这张卡',
    # material conditions
    'ALL_RITUAL_MATERIAL': r'只使用仪式怪兽作仪式召唤',
    'ALL_NORMAL_MATERIAL': r'只使用通常怪兽作仪式召唤',
    'ALL_EFFECT_MATERIAL': r'只使用效果怪兽作仪式召唤',
    'ALL_ARCHETYPE_MATERIAL': r'只使用「([^」]+)」怪兽作(?:仪式|融合|同调)召唤',
    # scope filter patterns
    'SCOPE_RITUAL': r'(?:自己场|场上)的仪式怪兽',
    'SCOPE_FUSION': r'(?:自己场|场上)的融合怪兽',
    'SCOPE_SYNCHRO': r'(?:自己场|场上)的同调怪兽',
    'SCOPE_XYZ': r'(?:自己场|场上)的超量怪兽',
    'SCOPE_LINK': r'(?:自己场|场上)的链接怪兽',
    # more timing
    'TURN_END': r'直到回合结束时',
    'THIS_TURN': r'这个回合',
    'WHILE_ON_FIELD': r'只要这张卡在场上存在',
    'POST_ACTIVATION': r'这个效果的发动后',
    # 素材行
    'LINK_MATERIAL_LINE': r'^(?:.{0,20}族)?(?:.{0,20}属性)?(?:「[^」]+」)?(?:.{0,10}以外的)?怪兽(\d+)只',
    'SYNCHRO_MATERIAL_LINE': r'^(?:.{0,20}族)?(?:.{0,20}属性)?调整[＋+].+',
    'FUSION_MATERIAL_LINE': r'^「([^」]+)」怪兽[＋+×].+',
    'XYZ_MATERIAL_LINE': r'^(\d+)星(?:「[^」]+」)?(?:通常)?怪兽×?(\d+)',
    # 关系性约束
    'RELATION_SAME_RACE': r'相同种族',
    'RELATION_DIFFERENT_ATTRIBUTE': r'属性不同',
    'RELATION_SAME_ATTRIBUTE': r'属性相同|相同属性',
    'RELATION_DIFFERENT_RACE': r'种族不同',
    'RELATION_DIFFERENT_NAME': r'卡名不同',
    'RELATION_SAME_LEVEL': r'等级相同|相同等级',
    'RELATION_LEVEL_SUM': r'等级合计(\d+)',
    # 守备表示特召
    'SS_DEFENSE': r'守备表示特殊召唤',
    'SS_FACEDOWN_DEFENSE': r'里侧守备表示特殊召唤',
    'SS_ATTACK': r'攻击表示特殊召唤',
    # 取对象免疫精细
    'TARGET_IMMUNE_CANNOT': r'不能把.{0,20}作为(?:效果)?的?对象',
    'TARGET_IMMUNE_NOT_BECOME': r'不会成为(?:效果)?的?对象',
    # 控制权转移方向
    'TAKE_CONTROL': r'(?:选择|选)对方场上.{0,10}得到(?:那个)?控制权',
    'GIVE_CONTROL': r'(?:自己场上).{0,10}控制权移给对方',
    # 全部怪兽
    'SELF_ALL_MONSTERS': r'自己场上(?:的全部怪兽|所有怪兽)',
    'OPPONENT_ALL_MONSTERS': r'对方场上(?:的全部怪兽|所有怪兽)',
    'ALL_CARDS_ON_FIELD': r'场上(?:的全部卡|所有卡)',
    # 条件式起动
    # P39-4: 衍生物产量检测模式
    'TOKEN_PRODUCE': r'(?:衍生物|token|Token|TOKEN)',
    'CONDITIONAL_IGNITION_HAND': r'这张卡在(?:手卡|手牌).{0,10}存在.{0,10}才能发动',
    'CONDITIONAL_IGNITION_GY': r'这张卡在墓地.{0,10}存在.{0,10}才能发动',
    'CONDITIONAL_IGNITION_HAND_GY': r'这张卡在手卡·墓地存在.{0,10}才能发动',
    'CONDITIONAL_IGNITION_BANISH': r'这张卡在除外(?:状态)?.{0,10}存在.{0,10}才能发动',
    # '各' AND来源
    'SOURCE_AND_EACH': r'从.{0,30}各.{0,5}(?:把|将)',
    # 属性/种族赋予
    'ATTRIBUTE_BECOMES': r'(?:这张卡的)?属性(?:也?)(?:变成|变为|当作|也当作|视为)([光暗地水炎风神])属性',
    'RACE_BECOMES': r'(?:这张卡的)?种族(?:也?)(?:变成|变为|当作|也当作|视为)',
    # LINK互相连接
    'MUTUAL_LINK': r'互相连接(?:状态)?',
    'EXTRA_LINK': r'额外连接(?:状态)?',
    # P55-ARCH-4 规则11: ConditionalEffectAmplification 模式
    'OPPONENT_AMPLIFICATION': r'对方场上.{0,30}存在的场合[,，](?:那些怪兽|那只怪兽|那些卡|它的)'
        r'(.+?)(?:[。．]|$)',
    'SELF_GY_AMPLIFICATION': r'自己墓地.{0,30}存在的场合[,，]这个效果变成'
        r'(.+?)(?:[。．]|$)',
    'LP_AMPLIFICATION': r'自己基本分比对方少的场合[,，](?:可以)?(?:再)?(.+?)(?:[。．]|$)',
}

# ===== 命名正则常量（供规则11直接导入使用） =====

PATTERN_OPPONENT_AMPLIFICATION = re.compile(
    r'对方场上.{0,30}存在的场合[,，](?:那些怪兽|那只怪兽|那些卡|它的)'
    r'(.+?)(?:[。．]|$)'
)
"""模式1（对方条件增强）：检测'对方场上...存在的场合，那些怪兽...'"""

PATTERN_SELF_GY_AMPLIFICATION = re.compile(
    r'自己墓地.{0,30}存在的场合[,，]这个效果变成'
    r'(.+?)(?:[。．]|$)'
)
"""模式2（自身墓地条件增强）：检测'自己墓地...存在的场合，这个效果变成...'"""

PATTERN_LP_AMPLIFICATION = re.compile(
    r'自己基本分比对方少的场合[,，](?:可以)?(?:再)?(.+?)(?:[。．]|$)'
)
"""模式3（LP条件追加）：检测'自己基本分比对方少的场合，可以再...'"""

# ===== 英文正则库 (REGEX_EN) =====


REGEX_EN: dict[str, str] = {
    'DRAW': r'draw (\d+) card',
    'SEARCH': r'add.*from.*[Dd]eck.*to.*hand',
    'SPECIAL_SUMMON': r'[Ss]pecial [Ss]ummon',
    'DESTROY': r'destroy(?!.*negate)',
    'BANISH': r'banish(?!.*negate)',
    'BANISH_FACEDOWN': r'banish face-down',
    'NEGATE_EFFECT': r'(?:negate|void)',
    'SEND_TO_GY': r'send.*to.*[Gg]raveyard',
    'TRIBUTE': r'[Tt]ribute',
    'RETURN_HAND': r'return.*to.*hand',
    'RETURN_DECK': r'return.*to.*[Dd]eck',
    'DISCARD': r'discard',
    'HARD_OPT': r'[Yy]ou can only use (?:this|each) effect.*once per turn',
    'QUICK_EFFECT': r'[Qq]uick [Ee]ffect',
    'DRAW_UNTIL': r'until.*hand.*draw',
    'DRAW_DISCARD': r'draw.*discard',
    'SEARCH_FROM_DECK': r'add.*from.*[Dd]eck.*to.*hand',
    'SS_FROM_DECK': r'[Ss]pecial [Ss]ummon.*from.*[Dd]eck',
    'SS_FROM_GY': r'[Ss]pecial [Ss]ummon.*from.*[Gg]raveyard',
    'NEGATE_SUMMON': r'[Nn]egate.*[Ss]ummon.*destroy',
    'NEGATE_ACTIVATION': r'[Nn]egate.*activation.*destroy',
    'LOCK_SEARCH': r'cannot add.*from [Dd]eck to hand',
    'LOCK_SS': r'cannot [Ss]pecial [Ss]ummon',
    'TARGET_IMMUNE': r'cannot be targeted',
    'DESTROY_IMMUNE': r'cannot be destroyed',
    'BATTLE_IMMUNE': r'cannot be destroyed by battle',
    'EFFECT_IMMUNE': r'unaffected by.*effects',
    'HARD_OPT_PER_EFFECT': r'[Yy]ou can only use each effect.*once per turn',
    'HAND_ACTIVATION': r'[Dd]iscard.*from.*hand.*[Aa]ctivate',
    'COST_TRIBUTE': r'[Tt]ribute (\d+) monster',
    'COST_DISCARD': r'[Dd]iscard (\d+) card',
    'COST_LP': r'[Pp]ay (\d+) LP',
    'CHOOSE_ONE': r'[Aa]ctivate (\d+) of the following effects',
    'PASSIVE': r'[Ww]hile.*on the field',
    'FLIP': r'^FLIP:',
    'RITUAL_CONDITION': r'[Rr]itual [Ss]ummon.*using',
    'NAME_TREATED': r'name.*treated as',
    'IGNORING_CONDITIONS': r'ignoring (?:its|their) [Ss]ummoning conditions',
    'FACEDOWN_BANISH': r'banish face-down',
    'SEND_TO_GY_EFFECT': r'send.*to.*[Gg]raveyard',
    'RETURN_TO_DECK': r'return.*to.*[Dd]eck',
    'RETURN_TO_HAND': r'return.*to.*hand',
    'PIERCING': r'piercing',
    'DIRECT_ATTACK': r'attack directly',
    'MULTI_ATTACK': r'attack.*twice|make.*second attack',
    'SPIN_BOTTOM': r'bottom of.*[Dd]eck',
    'EQUIP_ABSORB': r'equip.*to this card',
    'CONTROL_TAKE': r'take control of',
    'CONTROL_GIVE': r'give control of',
    'CANNOT_ATTACK': r'cannot attack',
    'CANNOT_DIRECT_ATTACK': r'cannot attack directly',
    'ALL_MONSTERS': r'all monsters',
    'ALL_CARDS': r'all cards',
    'BOTH_PLAYERS': r'both players',
    'ONCE_PER_TURN': r'once per turn',
    'UNTIL_END': r'until.*[Ee]nd.*[Pp]hase',
    'FOR_THE_REST': r'for the rest of this turn',
}

# ===== 日文正则库 (REGEX_JP) =====
REGEX_JP: dict[str, str] = {
    'DRAW': r'カードを(\d+)枚ドロー',
    'SEARCH': r'デッキから.{0,20}手札に加える',
    'SPECIAL_SUMMON': r'特殊召喚',
    'DESTROY': r'破壊する',
    'BANISH': r'除外する',
    'BANISH_FACEDOWN': r'裏側表示で除外する',
    'NEGATE': r'無効',
    'SEND_TO_GY': r'墓地へ送る',
    'TRIBUTE': r'リリース',
    'RETURN_HAND': r'手札に戻す',
    'RETURN_DECK': r'デッキに戻す',
    'DISCARD': r'捨てる',
    'TARGET_IMMUNE': r'対象にならない',
    'DESTROY_IMMUNE': r'破壊されない',
    'BATTLE_IMMUNE': r'戦闘では破壊されない',
    'UNAFFECTED': r'受けない',
    'QUICK_EFFECT': r'相手ターンでも発動できる',
    'HAND_ACTIVATION': r'手札から捨てて発動',
    'COST_TRIBUTE': r'(\d+)体をリリース',
    'COST_DISCARD': r'手札を(\d+)枚捨てる',
    'COST_LP': r'(\d+)ライフを支払う',
    'HARD_OPT_PER_EFFECT': r'このカード名の(?:①②③)?効果はそれぞれ1ターンに1度',
    'CHOOSE_ONE': r'以下の効果から(\d+)つを選択',
    'PASSIVE': r'このカードがフィールドに存在する限り',
    'FLIP': r'^リバース[:：]',
    'SUMMON_RULE': r'このカードは通常召喚できない',
    'RITUAL_CONDITION': r'「[^」]+」により降臨',
    'IGNORING_CONDITIONS': r'召喚条件を無見して',
    'FACEDOWN_BANISH': r'裏側表示で除外する',
    'PIERCING': r'貫通',
    'DIRECT_ATTACK': r'直接攻撃',
    'MULTI_ATTACK': r'(\d+)回攻撃',
    'CANNOT_ATTACK': r'攻撃できない',
    'ONCE_PER_TURN_DECL': r'1ターンに1度',
    'BOTH_PLAYERS': r'お互い',
    'OPPONENT_ONLY': r'相手',
}


def get_regex(lang: str, key: str) -> str:
    """按语言和键获取正则"""
    return {'zh': REGEX_ZH, 'en': REGEX_EN, 'jp': REGEX_JP}.get(lang, {}).get(key, '')
