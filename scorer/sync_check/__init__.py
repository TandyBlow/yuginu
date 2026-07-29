"""sync_check — 拆分包, 公开面保持不变。"""


from .enum_doc import SECTION_MAP, extract_enum_from_doc

from .enum_code import extract_enum_from_code

from .check_cli import check_sync, main

