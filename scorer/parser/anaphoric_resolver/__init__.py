"""anaphoric_resolver — 拆分包, 公开面保持不变。"""


from .constants import DEFAULT_SCOPE_GENERIC_ALL, ANAPHORA_PREFIXES, ANAPHORA_SUFFIXES, log_warning

from .finders_scan import find_all_anaphora_in_order, is_consumed, replace_anaphora_with_scopes, find_recent_countable_entity, find_nearest_entity_description

from .scopers import build_scope_from_description, extract_antecedent_scope

from .resolvers_text import resolve_anaphoric_references_consuming, resolve_anaphoric_references, resolve_anaphoric_reference

from .resolvers_atoms import resolve_anaphoric_references_in_atoms

