"""Engine probe specs: A + B + negative controls."""
from .probe_a import PROBES_A
from .probe_b import PROBES_B
from .probe_neg import NEGATIVE_CONTROLS

PROBES = PROBES_A + PROBES_B
