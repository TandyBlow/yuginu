"""surgery_card_db.py — card_db.py 类拆分手术(阶段1)。

CardDatabase 类 ~565 行(原 232-796), 方法带 self 不能抽顶层 helper。
**方法赋值法**: 把每个方法体 dedent 4 空格变模块级 _impl_<name>(self, ...),
精简类内用 `name = _impl_name` 赋值挂回; @staticmethod 去装饰器变模块级 _impl_normalize_atk/raw(无self)。
_ARCHETYPE_ALIASES(类属性) 提为模块级常量。

_build_card(237 行) 特殊: 文本推断段(原 428-525, 计算 ritual_spell_required/
treated_as_name/named_refs/field_refs/cannot_be_ss/cannot_be_ns/inferred_spirit/
field_slot_limits/cond_self_destruct/summon_freq/equipment_cap 11 个值)抽为
_impl_extract_text_inferred(self, desc, name, archetypes, monster_type, is_spirit) 返回 tuple。
段内还用 monster_type/is_spirit(块内实际依赖, 任务规范给的 3 参数签名不够, 已补)。
段内局部变量(cost_text/full_text/csd_match/rm/tm/required_state 等)不返回。
_impl_build_card 内该段替换为解包 11 元组。

__init__ 内联新类(不抽)。等价性由 refactor_equiv.py check 兜底(80 卡 + isd_extensions 探针)。
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'scorer', 'database', 'card_db.py')

# CardDatabase 方法行范围(1-indexed, inclusive; 来自拆分前 Read)
# __init__ 235-238 内联新类不抽。_ARCHETYPE_ALIASES 653-716 提模块常量。
METHODS = [
    ('resolve_alias',     240, 245),
    ('get_card_raw',      247, 265),
    ('get_archetypes',    267, 274),
    ('get_card',          276, 285),
    ('_load_card',        287, 313),
    ('_build_card',       315, 551),
    ('_normalize_atk',    553, 557),   # 重复 @staticmethod 装饰器 bug, 去装饰器
    ('_normalize_def',    559, 563),
    ('get_card_by_name',  565, 574),
    ('load_deck',         576, 595),
    ('load_deck_by_names',597, 604),
    ('search',            610, 651),
    ('_find_setcodes',    718, 736),
    ('search_ids',        738, 743),
    ('get_all_cards',     745, 756),
    ('search_quick',      758, 796),
]

# _build_card 内文本推断段(1-indexed, inclusive, 原行 428-525)
INFER_START, INFER_END = 428, 525
INFER_VARS = ['ritual_spell_required', 'treated_as_name', 'named_refs', 'field_refs',
              'cannot_be_ss', 'cannot_be_ns', 'inferred_spirit', 'field_slot_limits',
              'cond_self_destruct', 'summon_freq', 'equipment_cap']

CLASS_START, CLASS_END = 232, 796   # `class CardDatabase:` 整段(含末尾空行到 796)

with open(SRC, encoding='utf-8') as f:
    lines = f.readlines()


def block(s, e):
    return ''.join(lines[s-1:e])


def dedent4(text):
    """类方法体(基础 4 空格缩进) → 模块级函数体(去首层 4 空格)。"""
    out = []
    for ln in text.splitlines(keepends=True):
        if ln.startswith('    '):
            out.append(ln[4:])
        elif ln.strip() == '':
            out.append('\n')
        else:
            out.append(ln)
    return ''.join(out)


def extract_method_body(s, e):
    """取方法体 = 去掉签名(含跨行续签) + 前置 @decorator, 再 dedent4。"""
    chunk = block(s, e)
    clines = chunk.splitlines(keepends=True)
    # 去前置 @decorator(类内 4 空格缩进)
    while clines and clines[0].lstrip().startswith('@'):
        clines.pop(0)
    # 收集跨行签名直到括号平衡
    def_line = clines[0]
    depth = def_line.count('(') - def_line.count(')')
    i = 1
    while depth > 0 and i < len(clines):
        nxt = clines[i]
        depth += nxt.count('(') - nxt.count(')')
        i += 1
    body_clines = clines[i:]  # 签名之后全部行 = 方法体
    return dedent4(''.join(body_clines))


def build_impl_fn(name, s, e):
    """构造模块级 _impl_<name>(self, ...) 函数。签名第一参数 self(原样保留除 self 外形参)。

    从 def 行解析形参名, 加 self 前缀; @staticmethod(_normalize_atk/_normalize_def)无 self。
    """
    chunk = block(s, e)
    clines = chunk.splitlines(keepends=True)
    # 去前置 @decorator(类内装饰器有 4 空格缩进, lstrip 后判定)
    while clines and clines[0].lstrip().startswith('@'):
        clines.pop(0)
    # 签名可能跨多行(search_quick): 收集到括号平衡
    def_line = clines[0]
    sig_buf = [def_line]
    depth = def_line.count('(') - def_line.count(')')
    i = 1
    while depth > 0 and i < len(clines):
        nxt = clines[i]
        sig_buf.append(nxt)
        depth += nxt.count('(') - nxt.count(')')
        i += 1
    clines = clines[i-1:]  # 保留含最后签名行的位置, 下面 pop def_line
    # sig_buf 现含完整签名; 取最后一个非空行之后为 body 起点
    full_sig = ''.join(sig_buf)
    clines.pop(0)  # 去 def 头行(签名首行); 多行签名后续行已被 sig_buf 吃掉, clines 现从 body 首
    body = dedent4(''.join(clines))
    # 解析形参: 取完整签名里第一个 ( 到匹配 ) 之间
    paren = full_sig[full_sig.index('('):full_sig.rindex(')') + 1]
    # staticmethod 方法签名无 self → 模块级不加 self
    is_static = name in ('_normalize_atk', '_normalize_def')
    inner = paren[1:-1].strip()
    if is_static:
        # staticmethod: 原 def 签名第一参仍是 self → 模块级无 self, 去掉
        if inner.startswith('self,') or inner.startswith('self, '):
            inner = inner.split(',', 1)[1].strip()
        elif inner == 'self':
            inner = ''
        sig = '(' + inner + ')'
    elif inner.startswith('self'):
        sig = paren  # 已含 self
    else:
        sig = '(self, ' + inner + ')' if inner else '(self)'
    return f"def _impl_{name}{sig}:\n{body}\n\n\n"


# ---- 1. 构造 16 个 _impl_* 模块级函数 ----
impl_fns = []
for name, s, e in METHODS:
    impl_fns.append(build_impl_fn(name, s, e))

# ---- 2. _impl_build_card 内文本推断段替换为解包调用 ----
# 找到 _impl_build_card 函数文本, 把段(已 dedent, 原行 428-525 → dedent 后仍是连续块)
# 重新从 dedent 后的 build_card body 取段更稳: 用原始行号 dedent 一致。
build_body = extract_method_body(*METHODS[[n for n, *_ in METHODS].index('_build_card')][1:])
# dedent 后文本中, INFER_START..INFER_END 对应的行(1-indexed) = 原行号映射不变(dedent 不增删行)
infer_chunk_dedented = dedent4(block(INFER_START, INFER_END))
unpack_lhs = ', '.join(INFER_VARS)
replacement = f"    {unpack_lhs} = self._extract_text_inferred(desc, name, archetypes, monster_type, is_spirit)\n"
# 在 _impl_build_card body 里替换该段
build_body_new = build_body.replace(infer_chunk_dedented, replacement)
assert build_body_new != build_body, "FATAL: 文本推断段未在 _build_card 内匹配到(段边界有误)"

# 重建 _impl_build_card 函数(用 build_impl_fn 已构造的正确签名, 仅替换 body)
bc_idx = [n for n, *_ in METHODS].index('_build_card')
old_bc = impl_fns[bc_idx]
# old_bc = "def _impl_build_card(self, ...):\n<body>\n\n\n" — 替换 body
sig_part = old_bc[:old_bc.index(':\n') + 2]  # 'def _impl_build_card(self, ...):\n'
impl_fns[bc_idx] = f"{sig_part}{build_body_new}\n\n\n"

# ---- 3. _impl_extract_text_inferred 函数(段代码 dedent4 作函数体, 缩进+4) ----
infer_body = infer_chunk_dedented  # 已 dedent(原段内基础 8 空格 → 4 空格, 但要再作为函数体需 +4 回到 8)
# 重新: 段在 _build_card 内基础缩进是 8 空格(方法体内). dedent4 后变 4. 作为新函数体要回 8.
# 但 infer_chunk_dedented 是 block(428,525) dedent4 的结果 — block 本身是 8 空格基础. dedent4 → 4 空格.
# 作为模块级函数体需 4 空格缩进 → 正好! 直接用.
impl_extract = ("def _impl_extract_text_inferred(self, desc, name, archetypes, monster_type, is_spirit):\n"
                + infer_body + "\n    return " + unpack_lhs + "\n\n\n")

# ---- 4. _ARCHETYPE_ALIASES 提模块常量(dedent, 原 4 空格基础) ----
aliases_chunk = block(653, 716)  # 含注释行 + 赋值
aliases_module = dedent4(aliases_chunk)

# ---- 5. 重建精简 CardDatabase 类 ----
# 方法赋值清单(按公开/私有归类); _normalize_atk/_normalize_def 用 staticmethod()
# 顺序: 公开方法 + 私有方法
assignment_lines = []
for name, s, e in METHODS:
    if name in ('_normalize_atk', '_normalize_def'):
        assignment_lines.append(f"    {name} = staticmethod(_impl_{name})")
    else:
        assignment_lines.append(f"    {name} = _impl_{name}")
# _extract_text_inferred 也要挂到类(在 _impl_* 里)
assignment_lines.insert(
    [n for n, *_ in METHODS].index('_build_card'),
    "    _extract_text_inferred = _impl_extract_text_inferred"
)

new_class = '''class CardDatabase:
    """卡片数据库"""

    def __init__(self, cdb_path: str, strings_conf_path: str):
        self.conn = sqlite3.connect(cdb_path)
        self.string_table = StringTable(strings_conf_path)
        self._cache: dict[int, Card] = {}

    _ARCHETYPE_ALIASES = _ARCHETYPE_ALIASES
''' + '\n'.join(assignment_lines) + '\n'

# ---- 6. 拼装新文件: 删原类(232-796), 原位放新类, 末尾追加模块级函数 + 常量 ----
# 处理: lines[CLASS_START-1:CLASS_END] = [new_class]
# 但要先确认 232 行是 `class CardDatabase:` 且末尾干净
assert lines[CLASS_START-1].startswith('class CardDatabase:'), f"class 行不对: {lines[CLASS_START-1]!r}"

# 类体赋值在类定义时求值, 故 _impl_* 与 _ARCHETYPE_ALIASES 必须在类之前定义
before_class = aliases_module.rstrip() + '\n\n\n' + ''.join(impl_fns) + impl_extract
new_lines = lines[:CLASS_START-1] + [before_class, '\n\n', new_class] + lines[CLASS_END:]
new_text = ''.join(new_lines).rstrip() + '\n'

with open(SRC, 'w', encoding='utf-8') as f:
    f.write(new_text)

print(f"surgery done: {SRC}")
print(f"  new total lines: {new_text.count(chr(10))}")
print(f"  methods as _impl_*: {len(METHODS)}")
print(f"  _impl_extract_text_inferred: text-inference block extracted (11 vars)")
print(f"  _ARCHETYPE_ALIASES: lifted to module const")
