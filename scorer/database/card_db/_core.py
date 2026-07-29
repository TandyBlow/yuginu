"""_core — 由 card_db.py 拆出"""


import sqlite3
from ._string_table import StringTable
from model.card import Card
from ._builders import _impl__build_card, _impl__normalize_atk, _impl__normalize_def
from ._infer import _impl_extract_text_inferred
from ._loaders import _impl_resolve_alias, _impl_get_card_raw, _impl_get_archetypes, _impl_get_card, _impl__load_card, _impl_get_card_by_name, _impl_load_deck, _impl_load_deck_by_names, _impl_get_all_cards
from ._search import _impl_search, _impl__find_setcodes, _impl_search_ids, _impl_search_quick, _ARCHETYPE_ALIASES

class CardDatabase:
    """卡片数据库"""

    def __init__(self, cdb_path: str, strings_conf_path: str):
        self.conn = sqlite3.connect(cdb_path)
        self.string_table = StringTable(strings_conf_path)
        self._cache: dict[int, Card] = {}

    _ARCHETYPE_ALIASES = _ARCHETYPE_ALIASES
    resolve_alias = _impl_resolve_alias
    get_card_raw = _impl_get_card_raw
    get_archetypes = _impl_get_archetypes
    get_card = _impl_get_card
    _load_card = _impl__load_card
    _extract_text_inferred = _impl_extract_text_inferred
    _build_card = _impl__build_card
    _normalize_atk = staticmethod(_impl__normalize_atk)
    _normalize_def = staticmethod(_impl__normalize_def)
    get_card_by_name = _impl_get_card_by_name
    load_deck = _impl_load_deck
    load_deck_by_names = _impl_load_deck_by_names
    search = _impl_search
    _find_setcodes = _impl__find_setcodes
    search_ids = _impl_search_ids
    get_all_cards = _impl_get_all_cards
    search_quick = _impl_search_quick
