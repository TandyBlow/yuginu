"""R24 virtual card library register entry point (in-memory only)."""
from experiments.circular_v2.r231 import patches

from .virtual_base import ARCH, CIDS, cleanup, deck
from .virtual_reg_a import register_a
from .virtual_reg_b import register_b


def register():
    patches.install()
    register_a(CIDS)
    register_b(CIDS)


__all__ = ["ARCH", "CIDS", "cleanup", "deck", "register"]
