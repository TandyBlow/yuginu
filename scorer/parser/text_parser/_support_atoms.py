"""_support_atoms — syn/coh 卡级支援声明原子（_role_score_extra 通常怪兽支援 / coherence 解放代用）。

2026-08-15 完整语义模型：这两个跨卡支援信号由 parser 在效果解析后（_core.py 挂载）从
card.cdesc 直切发射，消费端经 declaration_atoms_by_type / has_declaration 读。category=declaration。
"""

import re

from model.card import AtomEffect

# NORMAL_MONSTER_SUPPORT：syn/_role_score_extra._score_generic_material_fodder 同款
# （5 上下文 elif 链 + 独立 dedicated_target 正则，逐字复刻）
_NMS_CONTEXTS = [
    (re.compile(r'(丢弃|破坏).{0,20}通常怪兽.{0,20}(抽|draw)', re.I), 'DISCARD_DRAW'),
    (re.compile(r'(仅以通常怪兽为对象|只能选择通常怪兽|通常怪兽才能攻击)'), 'OBJECT_ONLY'),
    (re.compile(r'(检索|加入手卡|特殊召唤|特召).{0,20}通常怪兽', re.I), 'SEARCH_SS'),
    (re.compile(r'通常怪兽.{0,20}(素材|祭品|解放).{0,20}(场合|时|可以)'), 'MATERIAL'),
]
_NMS_DEDICATED_RE = re.compile(r'(以通常怪兽为对象|选通常怪兽|选择通常怪兽)')


def extract_support_atoms(card) -> list:
    """卡级支援声明原子（cdesc/cdesc+cname 直切，忠实复刻旧跨卡扫描）。"""
    atoms = []
    cd = card.cdesc or ''
    if '通常怪兽' in cd:
        context = 'GENERIC'
        for _re_, _ctx in _NMS_CONTEXTS:
            if _re_.search(cd):
                context = _ctx
                break
        _p = {'context': context}
        if _NMS_DEDICATED_RE.search(cd):
            _p['dedicated_target'] = True
        atoms.append(AtomEffect(type="NORMAL_MONSTER_SUPPORT", declaration_payload=_p))
    # coherence/checks._check_tribute_accessibility 同款：cdesc + cname 拼接三词共现
    _t = (card.cdesc or '') + (card.cname or '')
    if '可以作为' in _t and '解放' in _t and '代替' in _t:
        atoms.append(AtomEffect(type="TRIBUTE_SUBSTITUTE", declaration_payload=True))
    for a in atoms:
        a.category = "declaration"
    return atoms
