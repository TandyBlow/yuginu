"""Alias module: python -m experiments.circular_v2.r21.optimize_joint."""
from .joint_opt import main, run_joint

__all__ = ["main", "run_joint"]

if __name__ == "__main__":
    raise SystemExit(main())
