"""_material — 由 text_parser.py 拆出，素材需求提取入口"""

from typing import Optional
from model.card import MaterialRequirement

from ._mat_xyz import __extract_material_xyz
from ._mat_link import __extract_material_link
from ._mat_link_variants import __extract_material_link_variants
from ._mat_synchro import __extract_material_synchro
from ._mat_fusion import __extract_material_fusion
from ._mat_other import __extract_material_other
from ._material_helpers import _extract_fusion_material2
from ._material_spec import _compute_segment_specificity

def _extract_material_requirement(text: str) -> Optional[MaterialRequirement]:
    """从卡片文本中提取素材需求结构化数据。
    返回 MaterialRequirement 或 None（若无匹配）。
    """
    for _helper in [
        __extract_material_xyz,
        __extract_material_link,
        __extract_material_link_variants,
        __extract_material_synchro,
        __extract_material_fusion,
        __extract_material_other,
    ]:
        _req = _helper(text)
        if _req is not None:
            return _req
    return None
