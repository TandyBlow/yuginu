"""en_jp_amp — 由 regex_library.py 拆出"""

import re

from .zh_patterns import REGEX_ZH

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
