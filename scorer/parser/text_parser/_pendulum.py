"""_pendulum — Extract pendulum effect text from desc field."""
import re
from model.card import Card


def _extract_pendulum_text(card: Card) -> str:
    """Extract pendulum effect from desc and return cleaned monster text.

    For pendulum monsters, the desc format is:
      ←N 【灵摆】 N→\\r?\\n{pendulum_effect}\\r?\\n【怪兽效果】\\r?\\n{monster_effect}

    Updates card.pendulum_effect if DB value is empty or doesn't contain
    numbered effect markers (①-⑳). Returns the text with pendulum section
    stripped (clean monster text for further parsing).
    """
    text = card.effect_text.strip()

    if card.pendulum_scale is not None and '【怪兽效果】' in text:
        pend_match = re.search(
            r'←\s*\d+\s*【[^】]+】\s*\d+\s*→\s*\r?\n(.*?)\r?\n【怪兽效果】',
            text, re.DOTALL
        )
        if pend_match:
            extracted = pend_match.group(1).strip()
            if extracted:
                # Only override DB pendulum_effect if empty or doesn't look
                # like a proper numbered effect text (contains ①-⑳)
                if not card.pendulum_effect or not re.search(r'[①-⑳]', card.pendulum_effect):
                    card.pendulum_effect = extracted
            # Remove pendulum section from monster text so it doesn't get
            # parsed as a monster effect
            text = re.sub(
                r'←\s*\d+\s*【[^】]+】\s*\d+\s*→\s*\r?\n.*?\r?\n【怪兽效果】\s*',
                '', text, count=1, flags=re.DOTALL
            )

    return text
