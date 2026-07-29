"""atom_catalog — 拆分包, 公开面保持不变。"""


from ._spec import AtomSpec

from ._derived import ATOM_CATALOG, ATOM_BASE_VALUES, ATOM_TO_EVENTS, EVENT_TO_ATOMS, ATOM_DAMAGE_FACTORS, build_base_values, build_atom_to_events, build_event_to_atoms, build_damage_factors

