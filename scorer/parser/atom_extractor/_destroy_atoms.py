"""DESTROY 构造规则：数量局部提取与两个原子工厂（由 _removal.py 拆出）"""
import re
from model.card import AtomEffect


def _destroy_quantity(text: str) -> int:
    """破坏数量的局部提取：仅收破坏子句紧邻数字（「选场上2张…破坏」/「破坏…2张」）；窗口内句读阻断，代价子句数字不入窗。"""
    m = re.search(r'(\d+)\s*张[^。，；\n]{0,8}破坏', text) or re.search(r'破坏[^。，；\n]{0,10}?(\d+)\s*张', text)
    return int(m.group(1)) if m else 1


def _destroy(atoms, qty, scopes, owner, targeting, is_resp=False):
    # 数量折进 base（链模型对 DESTROY 不乘 quantity，与 SEND_TO_GY 2026-10-02d 口径一致）；数量=1 时与旧 flat 值逐位相同
    atoms.append(AtomEffect(type="DESTROY", base_value=2.0 * qty, quantity=qty, scopes_groups=scopes,
                            is_responsive_removal=is_resp, is_targeting=targeting, target_owner=owner))


def _destroy_mass(atoms, scopes, owner, targeting):
    # 占位口径不变：全部→3 扁平（P48，占位不折）
    atoms.append(AtomEffect(type="DESTROY_MASS", base_value=3.5, quantity=3, scopes_groups=scopes,
                            is_targeting=targeting, target_owner=owner))
