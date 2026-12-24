"""Alias module: python -m experiments.circular_v2.r21.generate_guide."""
from .guide import generate_guide, main

__all__ = ["main", "generate_guide"]

if __name__ == "__main__":
    raise SystemExit(main())
