"""Shared patch registries and original function slots."""
_ORIG = {}
_VIRTUAL_SEMANTICS = {}
_NORM_CACHE = {}
_INSTALLED = False


def register_virtual_semantics(cid, sem):
    _VIRTUAL_SEMANTICS[int(cid)] = sem


def clear_virtual_semantics():
    _VIRTUAL_SEMANTICS.clear()
