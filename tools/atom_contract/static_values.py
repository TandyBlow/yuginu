"""Conservative finite string evaluation; unresolved is explicit, never guessed."""
import ast
import itertools


def values(node, bindings, triggers=()):
    if node is None:
        return set()
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return {node.value}
    if isinstance(node, ast.Name):
        return bindings.get(node.id, set())
    if isinstance(node, ast.IfExp):
        return values(node.body, bindings, triggers) | values(node.orelse, bindings, triggers)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = values(node.left, bindings, triggers), values(node.right, bindings, triggers)
        return {x + y for x, y in itertools.product(a, b)} if len(a) * len(b) < 20000 else set()
    if isinstance(node, ast.Attribute) and node.attr == 'name':
        if isinstance(node.value, ast.Attribute) and node.value.attr == '_trigger_condition':
            return set(triggers)
    if isinstance(node, ast.JoinedStr):
        parts = [values(n.value if isinstance(n, ast.FormattedValue) else n, bindings, triggers)
                 for n in node.values]
        if all(parts) and len(list(itertools.islice(itertools.product(*parts), 20001))) < 20001:
            return {''.join(p) for p in itertools.product(*parts)}
    return set()


def local_bindings(tree, triggers=()):
    """Flow-insensitive overapproximation, local scope only; not a reachability proof."""
    bindings = {}
    nodes = list(scope_nodes(tree))
    sequences = {target.id: n.value for n in nodes if isinstance(n, ast.Assign)
                 for target in n.targets if isinstance(target, ast.Name)}
    for _ in range(12):
        changed = False
        for n in nodes:
            targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, ast.AnnAssign) else []
            for target in targets:
                if isinstance(target, ast.Name):
                    old = bindings.get(target.id, set())
                    new = old | values(n.value, bindings, triggers)
                    if new != old:
                        bindings[target.id] = new
                        changed = True
            if isinstance(n, ast.For) and isinstance(n.target, (ast.Tuple, ast.List)):
                seq = sequences.get(n.iter.id) if isinstance(n.iter, ast.Name) else n.iter
                if isinstance(seq, (ast.List, ast.Tuple)):
                    for i, target in enumerate(n.target.elts):
                        if isinstance(target, ast.Name):
                            found = set().union(*(values(row.elts[i], bindings, triggers)
                                for row in seq.elts if isinstance(row, (ast.Tuple, ast.List)) and len(row.elts) > i))
                            old = bindings.get(target.id, set())
                            if found - old:
                                bindings[target.id] = old | found
                                changed = True
        if not changed:
            break
    return bindings


def scope_nodes(tree):
    yield tree
    for child in ast.iter_child_nodes(tree):
        if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield from scope_nodes(child)


def callee(node):
    return ast.unparse(node.func) if isinstance(node, ast.Call) else ''
