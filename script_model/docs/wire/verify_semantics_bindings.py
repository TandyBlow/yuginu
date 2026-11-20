"""证据指针绑定事实层（零生产导入）——verify_semantics_proofs 调用。

- closure_contained：指针途经 FuncLit/LocalFuncDef 体=词法定义≠执行；
- assigned_names：函数体流不敏感赋值名集（flat_binds 键镜像），
  接收者改写判别用；
- reference_valid：指针处的引用按冻结规则是否真实（生产可出边）——
  闭包体内、根遮蔽/未解析、函数键覆写失效、裸名已绑定、指针不可解析、
  top_body 位置（不充当入口）均 False；
- callee_root_unshadowed：调用位名字根未被局部绑定遮蔽（aux 命名空间
  语境，非文本拼写）；
- validate_row_facts：行级身份与完整性——function 须与 site 词法身份
  一致（不可替换函数保留原 site）；no_entry 须有输入依据（fn 非
  handler）；resolution_complete 且在支持范围内时已知 handler 入口
  不得缺失；
- stmt_span：指针最近语句祖先的 span（工厂锚深度核验用）。
"""
from verify_semantics_binding_path import _PathBinding, _field_key, _nodes


def resolve(doc, pointer):
    node = doc
    for token in pointer.split("/")[1:]:
        token = token.replace("~1", "/").replace("~0", "~")
        node = node[int(token)] if isinstance(node, list) else node[token]
    return node


def enclosing_function(ptr):
    segs = ptr.split("/")
    if len(segs) > 2 and segs[1] == "functions":
        return segs[2].replace("~1", "/").replace("~0", "~")
    return None


def closure_contained(script, ptr):
    segs = ptr.split("/")
    for end in range(2, len(segs)):
        try:
            node = resolve(script, "/".join(segs[:end]))
        except (KeyError, IndexError, ValueError, TypeError):
            continue
        if isinstance(node, dict) and node.get("node") in ("FuncLit",
                                                           "LocalFuncDef"):
            return True
    return False


def assigned_names(script, fn):
    fndef = (script.get("functions") or {}).get(fn) or {}
    out = set()
    for n in _nodes(fndef.get("body") or {}):
        tag = n.get("node")
        if tag in ("LocalAssign", "Assign"):
            out.update(t["id"] for t in n.get("targets") or []
                       if isinstance(t, dict) and t.get("node") == "Name")
        elif tag == "LocalFuncDef":
            out.add(n.get("name"))
        elif tag == "ForNumStep":
            out.add(n.get("var"))
        elif tag == "ForInStep":
            out.update(n.get("targets") or [])
    return out


def stmt_span(script, ptr):
    segs = ptr.split("/")
    for end in range(len(segs) - 1, 1, -1):
        try:
            node = resolve(script, "/".join(segs[:end]))
        except (KeyError, IndexError, ValueError, TypeError):
            continue
        if isinstance(node, dict) and "span" in node:
            return node.get("span")
    return None


def reference_valid(script, ptr):
    if closure_contained(script, ptr) or enclosing_function(ptr) is None:
        return False
    try:
        node = resolve(script, ptr)
        path = _PathBinding(script, ptr)
    except (KeyError, IndexError, ValueError, TypeError):
        return False
    if path.state is None:
        return False
    binds, dead = path.state["binds"], path.state["dead"]
    key, root = _field_key(node)
    if key is not None:
        return key in path.keys and key not in dead \
            and path.root_self(root, binds)
    nid = node.get("id") if isinstance(node, dict) else None
    return node.get("node") == "Name" and nid in path.keys \
        and nid not in binds


def callee_root_unshadowed(doc, call_ptr):
    """调用位 callee 的名字根未被局部绑定遮蔽（跨库语境非文本拼写）。"""
    try:
        node = resolve(doc, call_ptr + "/callee")
        path = _PathBinding(doc, call_ptr + "/callee")
    except (KeyError, IndexError, ValueError, TypeError):
        return False
    if path.state is None:
        return False
    _key, root = _field_key(node)
    root = root or (node.get("id") if isinstance(node, dict)
                    and node.get("node") == "Name" else None)
    return root is not None and root not in path.state["binds"]


def validate_row_facts(script, row, handlers):
    """行级身份与结论完整性：结论不得无输入依据（V05/V06 面）。"""
    site = row.get("site")
    fn = row.get("function") or None
    if site and site.startswith("/functions/"):
        assert enclosing_function(site) == fn, \
            f"行函数与 site 词法身份不符 {site} {fn}"
    if "no_entry" in (row.get("unknown_reasons") or []):
        assert not handlers.get(fn or ""), f"no_entry 缺输入依据 {fn}"
    if row["effect_attribution"]["resolution_complete"] and not row["lib"] \
            and not row["closure_lexical"] and not row["chain_truncated"]:
        covered = {(e["effect_index"], e["role"])
                   for e in row["effect_attribution"]["entries"]}
        missing = [tuple(hr) for hr in handlers.get(fn or "", [])
                   if tuple(hr) not in covered]
        assert not missing, f"已知 handler 入口缺失 {fn} {missing}"
