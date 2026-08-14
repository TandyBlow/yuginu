"""_pendulum — Split pendulum card desc into monster text and pendulum text."""
import re
from model.card import Card

# 灵摆卡 desc 分隔符：效果灵摆用【怪兽效果】，通常灵摆用【怪兽描述】。
# 格式：←N 【灵摆】 N→\r?\n{灵摆效果}\r?\n{分隔符}\r?\n{怪兽效果/风味文本}
_PENDULUM_SECTION = re.compile(
    r'←\s*\d+\s*【[^】]+】\s*\d+\s*→\s*\r?\n(.*?)\r?\n【怪兽(?:效果|描述)】\s*',
    re.DOTALL,
)


def _extract_pendulum_text(card: Card) -> tuple[str, str]:
    """拆分灵摆卡 desc，返回 (主效果文本, 灵摆效果文本)。

    灵摆效果文本 = 刻度头「←N 【灵摆】 N→」与分隔符之间的段落；
    主效果文本 = 剥掉灵摆段与分隔符后的剩余文本。
    通常灵摆（TYPE_NORMAL）用【怪兽描述】作分隔符，其后是风味文本而非效果。

    非灵摆卡或 desc 无刻度头时返回 (原文本, "")——由调用方按类型分派决定如何使用。
    """
    text = card.cdesc.strip()
    m = _PENDULUM_SECTION.match(text)
    if not m:
        # 已拆分态（cdesc=主效果文本，cpend=灵摆效果文本）：直接返回，保持幂等，
        # 避免二次解析时灵摆段因刻度头已剥离而静默丢失。
        return text, (card.cpend or "").strip()
    return text[m.end():], m.group(1).strip()
