"""Static card identity facade (compatibility re-exports)."""
from . import paths
from .identity_data import (ATTRS, ATTR_ZH, LOC_NAMES, RACES, RACE_ZH,
                            TYPE_CONTINUOUS, TYPE_COUNTER, TYPE_EFFECT,
                            TYPE_EQUIP, TYPE_FIELD, TYPE_FUSION, TYPE_LINK,
                            TYPE_MONSTER, TYPE_NORMAL, TYPE_PENDULUM,
                            TYPE_QUICKPLAY, TYPE_RITUAL, TYPE_SPELL,
                            TYPE_SYNCHRO, TYPE_TRAP, TYPE_TUNER, TYPE_XYZ,
                            _LOADED, _LOCK, _VIRTUAL, _decode_level, _load,
                            _load_setnames, archetype_ids, archetype_names,
                            clear_virtual, raw, register_virtual,
                            virtual_base)
from .identity_core import identity, name, name_key
from .identity_filter import (_neg_match, _type_zh, describe_filter_zh,
                              describe_zh, filter_empty, match_filter)
