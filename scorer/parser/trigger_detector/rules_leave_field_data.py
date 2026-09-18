"""rules_leave_field_data — _rule_leave_field_events 的只读模式表 (数据/逻辑分离)。"""

import re

from model.card import TriggerCondition as TC

# 离场置换子句（"从场上离开的场合除外/回到卡组"）——去向是结果，不是触发条件
_LEAVE_REPLACEMENT_RE = re.compile(
    r'从场上离开的场合(?:除外|从游戏[内外]?除外|送入墓地|送去墓地|加入手卡|回到[^。，\n]{0,8}|返回[^。，\n]{0,8})')

# 事件型触发条件（即使含"才能发动"也是触发，非cost）
# 注意：_EVENT_TRIGGER_EVENTS 在 _PHASE_EVENTS 之前检查，因为"怪兽的效果·魔法·陷阱卡发动时"等
# 具体事件触发条件的优先级高于阶段触发（如"准备阶段时"可能是延迟效果的时间描述而非本卡触发条件）
_EVENT_TRIGGER_EVENTS = [
    # P??-FIX: 控制权转移触发——即使含「才能发动」也属于触发事件（卡95174353 阿米巴）
    (r'控制权转移', TC.ON_CONTROL_TRANSFERRED),
    (r'这张卡[的]?(?:战斗|攻击)破坏[^。，\n]{0,40}?怪兽[^。，\n]{0,40}?(?:时|场合)', TC.ON_BATTLE_DESTROYED_OPPONENT_MONSTER),
    (r'(?:自己的)?怪兽战斗破坏[^。，\n]{0,40}?怪兽[^。，\n]{0,40}?(?:时|场合)', TC.ON_BATTLE_DESTROYED_OPPONENT_MONSTER),
    (r'被(?:战斗[·.]?效果|战斗|效果)破坏的场合', TC.ON_DESTROYED),
    (r'被破坏的场合', TC.ON_DESTROYED),
    (r'被对方破坏(?:的场合|时)', TC.ON_DESTROYED_BY_OPPONENT),
    (r'伤害计算时', TC.ON_DAMAGE_STEP_CALC),
    (r'伤害步骤开始时', TC.ON_DAMAGE_STEP_START),
    (r'伤害步骤结束时', TC.ON_DAMAGE_STEP_END),
    (r'伤害计算后', TC.ON_DAMAGE_STEP_AFTER),
    (r'攻击宣言', TC.ON_ATTACK_DECLARED),
    (r'宣言直接攻击(?:时|的场合)', TC.ON_ATTACK_DECLARED),
    # 受到攻击触发——"受到...攻击的场合"（如幻影妖精8687195）
    (r'受到[^。，\n]{0,40}攻击(?:的场合|时)', TC.ON_ATTACK_DECLARED),
    # 被选择作为攻击对象触发——"被选择作为对方怪兽的攻击对象时"（如暗黑剑龙79409334）
    (r'被选择作为[^。，\n]{0,40}攻击对象(?:的场合|时)', TC.ON_ATTACK_DECLARED),
    # 送墓触发——从手卡以外/场上/卡组送去墓地的场合
    # 允许中间有「自己」「对方」等文本（如「从自己场上送去自己墓地时」）
    (r'送去[^，。\n]{0,20}?墓地(?:的场合|时)', TC.ON_SENT_TO_GY),
    # 战斗伤害触发——"给与对方战斗伤害时才能发动"等事件型触发
    (r'(?:给予|给与|造成).{0,8}战斗伤害', TC.ON_BATTLE_DAMAGE),
    # 卡片发动触发——"怪兽的效果·魔法·陷阱卡发动时"等（对方/自己/任意方动作触发）
    (r'(?:怪兽(?:的)?效果[·・]魔法[·・]陷阱卡|魔法[·・]陷阱卡|魔法[·・]陷阱[·・]效果怪兽的效果|魔法[·・]陷阱[·・]怪兽的效果|效果怪兽的效果[·・]魔法[·・]陷阱)发动(?:时|的场合)', TC.ON_OTHER_CARD_ACTIVATE),
    # P??-FIX: 单类型魔法/陷阱卡发动触发——"通常魔法发动时/的场合""通常陷阱发动时/的场合"等
    # 旧卡使用特定卡片类型名作为触发条件，不匹配"魔法·陷阱卡"复合模式
    (r'(?:通常魔法|速攻魔法|永续魔法|装备魔法|场地魔法|仪式魔法|通常陷阱|永续陷阱|反击陷阱)发动(?:时|的场合)', TC.ON_OTHER_CARD_ACTIVATE),
    # FIX-80993256: 单类型怪兽效果发动触发——"怪兽的效果发动时""怪兽效果发动时"
    # 旧卡/特定卡仅述及怪兽效果发动（不涉及魔法·陷阱卡），无需"·魔法·陷阱卡"复合模式
    (r'怪兽(?:的)?效果发动(?:时|的场合)', TC.ON_OTHER_CARD_ACTIVATE),
    # P??-FIX: 装备怪兽把效果发动时——中文"把效果发动"结构
    (r'(?:把|将|让).{0,20}效果发动(?:时|的场合)', TC.ON_OTHER_CARD_ACTIVATE),
    (r'成为.{1,60}对象', TC.ON_TARGETED),
    # 全池审计#5: 补充 UNKNOWN 触发模式（79 张零散卡，以下覆盖主要块）
    # 被...丢弃去墓地时（电蛇/伊比：被对方效果从手卡丢弃去墓地时抽卡/伤害）
    (r'被[^。]{0,30}(?:丢弃|舍弃)去墓地(?:时|的场合)', TC.ON_DISCARD),
    # 造成...伤害的时候（假面魔道士：造成对方基本分伤害时抽卡）
    (r'造成[^。]{0,30}(?:基本分|生命值)?伤害(?:的时候|时|的场合)', TC.ON_EFFECT_DAMAGE),
    # 有...连锁的场合（连爆魔人：有魔法·陷阱卡连锁时给伤害）
    (r'有[^。]{0,15}连锁的场合', TC.ON_CHAIN),
    # 被攻击触发（铁蝎：怪兽攻击这张卡的场合；幻影壁：向这张卡攻击的怪兽）
    (r'攻击(?:这张卡|此卡)(?:的场合|时)|向这张卡攻击的', TC.ON_ATTACK_DECLARED),
    # 每次...魔法/陷阱卡发动（自然甲虫：每次魔法卡发动攻守交换）
    (r'每次[^。]{0,10}(?:魔法|陷阱|魔法·陷阱)卡?发动', TC.ON_OTHER_CARD_ACTIVATE),
    # 召唤·反转召唤时（杀龙者：在场上召唤·反转召唤时破坏龙族怪兽）
    (r'(?:在场上)?召唤·反转召唤(?:时|成功)', TC.ON_SUMMON),
]

# 阶段触发：仅当文本不含"才能发动"时检查（否则阶段词是发动条件而非被动触发时机）
# _PHASE_EVENTS 在 _EVENT_TRIGGER_EVENTS 之后检查，避免"准备阶段时"等延迟效果
# 时间描述被误判为本卡的触发条件（如入魔雷神鸟的"在下次的准备阶段时回到场上"）
_PHASE_EVENTS = [
    (r'结束阶段(?:时|的场合|开始|以)', TC.ON_END_PHASE),
    # P??-FIX: "自己结束阶段发动" / "结束阶段发动" → ON_END_PHASE（卡6285791 邪恶蠕虫兽）
    (r'结束阶段发动', TC.ON_END_PHASE),
    (r'每次(?:自己的?|对方的?)?结束阶段', TC.ON_END_PHASE),
    # P??-FIX: "每N个结束阶段"（卡73574678 亚马逊吹箭兵 使用"每1个"代替"每次"）
    (r'每\d*个(?:自己的?|对方的?)?结束阶段', TC.ON_END_PHASE),
    # P??-FIX: "准备阶段发动"（卡6616912 时械神 加百利恩）
    (r'准备阶段发动', TC.ON_STANDBY_PHASE),
    (r'准备阶段(?:时|的场合|开始|以)', TC.ON_STANDBY_PHASE),
    (r'每次(?:自己的?|对方的?)?准备阶段', TC.ON_STANDBY_PHASE),
    # P??-FIX: "每N个准备阶段"（卡73574678 亚马逊吹箭兵）
    (r'每\d*个(?:自己的?|对方的?)?准备阶段', TC.ON_STANDBY_PHASE),
    # P??-FIX: "战斗阶段结束时"（卡6616912 时械神 加百利恩）
    (r'战斗阶段(?:结束)?(?:时|的场合|开始|以)', TC.ON_BATTLE_PHASE),
    (r'主要阶段(?:时|的场合|开始|以)', TC.ON_MAIN_PHASE),
]

# 通用离场/战斗/交互事件（文本不含"才能发动"时检查）
_LEAVE_FIELD_EVENTS = [
    # Owner细分
    (r'被对方的效果破坏', TC.ON_DESTROYED_BY_OPPONENT_EFFECT),
    (r'被对方战斗破坏', TC.ON_DESTROYED_BY_OPPONENT_BATTLE),
    # P??-FIX: 被[中间文本]对方[中间文本]战斗破坏——如「被和对方怪兽的战斗破坏」（§章鲛#2584136）
    (r'被[^。，\n]{0,15}对方[^。，\n]{0,15}战斗破坏', TC.ON_DESTROYED_BY_OPPONENT_BATTLE),
    (r'被自己的效果破坏|被己方的效果破坏', TC.ON_DESTROYED_BY_OWN),
    (r'因对方.{0,10}送去墓地|被对方.{0,10}送去墓地', TC.ON_SENT_TO_GY_BY_OPPONENT),
    (r'因自己.{0,10}送去墓地|被自己.{0,10}送去墓地', TC.ON_SENT_TO_GY_BY_OWN),
    (r'被对方除外', TC.ON_BANISHED_BY_OPPONENT),
    (r'因对方从场上离开', TC.ON_LEFT_FIELD_BY_OPPONENT),
    (r'因对方.{0,5}送去墓地', TC.ON_SENT_TO_GY),
    (r'被对方除外', TC.ON_BANISHED),
    # 来源细分——P25修复·精确子类型匹配
    (r'从手卡被除外|从手卡除外的场合|从手卡除外的', TC.ON_BANISHED_FROM_HAND),
    (r'从手卡·墓地除外的场合|从手卡·墓地(?:被)?除外的', TC.ON_BANISHED_FROM_HAND_GY),
    (r'从墓地除外的场合|从墓地除外的', TC.ON_BANISHED_FROM_GY),
    (r'从场上除外的场合|从场上除外的|从自己场上除外的', TC.ON_BANISHED_FROM_FIELD),
    (r'从卡组除外的场合|从卡组(?:被)?里侧除外的|从卡组除外的', TC.ON_BANISHED_FROM_DECK),
    # 通用
    # P??-FIX: 被[中间文本]战斗破坏——如「被和对方怪兽的战斗破坏」中先被上方对手模式捕获，
    # 但仍有纯「被...战斗破坏」无「对方」词的兜底
    (r'被战斗破坏', TC.ON_BATTLE_DESTROYED),
    (r'被[^。，\n]{0,20}战斗破坏', TC.ON_BATTLE_DESTROYED),
    (r'被.{0,8}的?效果破坏', TC.ON_EFFECT_DESTROYED),
    (r'被破坏', TC.ON_DESTROYED),
    (r'被[^。，\n]{0,20}送去墓地', TC.ON_SENT_TO_GY),
    (r'从场上离开', TC.ON_LEAVE_FIELD),
    (r'被除外', TC.ON_BANISHED),
    (r'被解放', TC.ON_TRIBUTED),
    (r'回到手卡', TC.ON_RETURNED_TO_HAND),
    (r'回到卡组|返回卡组', TC.ON_RETURNED_TO_DECK),
    (r'作为(?:同调|融合|链接|连接|超量)素材', TC.ON_USED_AS_MATERIAL),
    # 战斗
    (r'攻击宣言', TC.ON_ATTACK_DECLARED),
    (r'宣言直接攻击(?:时|的场合)', TC.ON_ATTACK_DECLARED),
    # 战斗进行触发——"和对方怪兽进行战斗的场合"等无破坏语义的战斗触发
    (r'进行战斗的场合', TC.ON_ATTACK_DECLARED),
    # Note: ON_BATTLE_DAMAGE moved to _EVENT_TRIGGER_EVENTS list above to allow
    # matching even when text contains "才能发动" (e.g. card 7102732 effect ③)
    # (r'(?:给予|给与).{0,8}战斗伤害', TC.ON_BATTLE_DAMAGE),
    # P49-FIX-2: 非自身主语战斗破坏——3种精确句式
    (r'自己的「([^」]+)」怪兽的战斗让怪兽被破坏(?:的)?时/?(?:场合)', TC.ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER),
    (r'自己的「([^」]+)」怪兽战斗破坏(?:对方)?怪兽时/场合', TC.ON_BATTLE_DESTROYED_ARCHETYPE_MONSTER),
    # P49-FIX-2: 泛用非自身主语战破（第12期使役式+直陈式）
    (r'(?:怪兽|\S+)的战斗让怪兽被破坏(?:送去墓地)?的?时/?(?:场合)', TC.ON_BATTLE_DESTROYED_MONSTER_ALL),
    (r'(?:怪兽|\S+)怪兽的战斗让(?:对方)?怪兽被破坏(?:的)?场合', TC.ON_BATTLE_DESTROYED_MONSTER_ALL),
    (r'(?:怪兽|\S+)怪兽战斗破坏(?:对方)?怪兽时/场合', TC.ON_BATTLE_DESTROYED_MONSTER_ALL),
    # P18修复: 自身约束战破（"这张卡战斗破坏..."）
    (r'这张卡[的]?(?:战斗|攻击)破坏[^。，\n]{0,40}?怪兽[^。，\n]{0,40}?(?:时|场合)', TC.ON_BATTLE_DESTROYED_OPPONENT_MONSTER),
    (r'(?:自己的)?怪兽战斗破坏[^。，\n]{0,40}?怪兽[^。，\n]{0,40}?(?:时|场合)', TC.ON_BATTLE_DESTROYED_OPPONENT_MONSTER),
    (r'伤害计算时', TC.ON_DAMAGE_STEP_CALC),
    (r'伤害步骤开始时', TC.ON_DAMAGE_STEP_START),
    (r'伤害步骤结束时', TC.ON_DAMAGE_STEP_END),
    (r'伤害计算后', TC.ON_DAMAGE_STEP_AFTER),
    (r'伤害步骤', TC.ON_DAMAGE_STEP),
    # 交互
    # P??-FIX: 控制权转移触发——「控制权转移给对方时」（卡95174353 阿米巴）
    (r'控制权转移', TC.ON_CONTROL_TRANSFERRED),
    # P57-ARCH-2: 观察者型触发条件——以字段卡为对象的效果发动时
    (r'以这张卡以外的自己场上.{0,15}为对象.{0,15}发动', TC.ON_EFFECT_TARGETING_ARCHETYPE),
    (r'以.{0,20}为对象.{0,10}(?:发动的效果|魔法.{0,3}陷阱卡.{0,3}发动|怪兽效果)', TC.ON_ANY_EFFECT_TARGETING),
    # P57-ARCH-2: ON_EFFECT_TARGETING_EXACT_NAME——以指定卡名为对象的效果发动
    (r'以「([^」]+)」为对象.{0,10}发动', TC.ON_EFFECT_TARGETING_EXACT_NAME),
    (r'以这张卡以外的.{0,30}为对象的效果.{0,10}发动', TC.ON_EFFECT_TARGETING_CARD_TYPE),
    (r'连锁\d+以上', TC.ON_CHAIN),
    (r'受到.{0,5}效果伤害', TC.ON_EFFECT_DAMAGE),
    (r'被装备卡装备|卡被装备', TC.ON_EQUIPPED),
    # 阶段
    (r'结束阶段(?:时|的场合)', TC.ON_END_PHASE),
    (r'每次(?:自己的?|对方的?)?结束阶段', TC.ON_END_PHASE),
    (r'每\d*个(?:自己的?|对方的?)?结束阶段', TC.ON_END_PHASE),
    (r'准备阶段(?:时|的场合|开始)', TC.ON_STANDBY_PHASE),
    (r'每次(?:自己的?|对方的?)?准备阶段', TC.ON_STANDBY_PHASE),
    (r'每\d*个(?:自己的?|对方的?)?准备阶段', TC.ON_STANDBY_PHASE),
    # P??-FIX: "战斗阶段结束时"（卡6616912 时械神 加百利恩）
    (r'战斗阶段(?:结束)?(?:时|的场合|开始)', TC.ON_BATTLE_PHASE),
    (r'主要阶段(?:时|的场合|开始)', TC.ON_MAIN_PHASE),
    (r'(?:基本分|LP)(?:变化|回复|支付)', TC.ON_LP_CHANGE),
    # 其他
    (r'抽卡(?:时|的场合|阶段)', TC.ON_DRAW),
    (r'被丢弃(?:时|的场合)', TC.ON_DISCARD),
    (r'对方(?:[对把]|怪兽|魔法|陷阱|从|在|卡组|场上|墓地|的效果|手卡).{0,30}(?:发动|召唤|特殊召唤)', TC.ON_OTHER_CARD_ACTIVATE),
    # P??-FIX: 自身/对方回合有其他卡发动触发——"自己回合有场地魔法卡发动的场合"等
    (r'(?:自己|对方)回合有[^，。\n]{0,30}发动的场合', TC.ON_OTHER_CARD_ACTIVATE),
    (r'超量素材被取除', TC.ON_DETACHED_AS_XYZ_MATERIAL),
    (r'成为超量素材', TC.ON_ATTACHED_AS_XYZ_MATERIAL),
    # 自身特召触发
    (r'自己把.{0,10}特殊召唤的场合', TC.SELF_SPECIAL_SUMMONS_EXACT_NAME),
]
