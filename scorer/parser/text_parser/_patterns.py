"""_patterns — 由 text_parser.py 拆出，汇集全部 preamble 剥离正则"""

from ._patterns_data_a import _PREAMBLE_PATTERNS_A
from ._patterns_data_b import _PREAMBLE_PATTERNS_B

_PREAMBLE_PATTERNS = _PREAMBLE_PATTERNS_A + _PREAMBLE_PATTERNS_B
