"""fixup_text_parser_imports.py — 给 text_parser/ 各子模块补全跨模块 import。

扫描各子模块代码中引用的函数名, 查找其他子模块导出的函数名,
自动补 `from ._mod import name` 到对应文件。
"""
import os, re, sys

PKG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   'scorer', 'parser', 'text_parser')

if not os.path.isdir(PKG):
    raise SystemExit(f"Package not found: {PKG}")

# Step 1: Build index of {function_name: module_name} from all _*.py files
exports = {}  # name -> module
for fname in sorted(os.listdir(PKG)):
    if fname.startswith('_') and fname.endswith('.py') and fname != '__init__.py':
        modname = fname[:-3]  # _core, _segment_text, etc.
        fpath = os.path.join(PKG, fname)
        with open(fpath, encoding='utf-8') as f:
            content = f.read()
        # Find all def statements in this module
        for m in re.finditer(r'^def (\w+)', content, re.MULTILINE):
            exports[m.group(1)] = modname

print(f"Indexed {len(exports)} exports from modules in {PKG}")

# Step 2: For each module, find names used but not defined or imported
imports_to_add = {}  # modname -> set of (sibling_mod, name)

for fname in sorted(os.listdir(PKG)):
    if not (fname.startswith('_') and fname.endswith('.py') and fname != '__init__.py'):
        continue
    modname = fname[:-3]
    fpath = os.path.join(PKG, fname)
    with open(fpath, encoding='utf-8') as f:
        lines = f.readlines()

    # Collect names defined in this module
    defined = set()
    for ln in lines:
        m = re.match(r'^def (\w+)', ln)
        if m:
            defined.add(m.group(1))
        m = re.match(r'^(\w+) = ', ln)  # T = TriggerCondition
        if m:
            defined.add(m.group(1))

    # Collect names imported
    imported = set()
    import_line = False
    for ln in lines:
        if ln.startswith('from ') or ln.startswith('import '):
            import_line = True
        elif import_line and ln.startswith(' '):
            continue  # continuation of import
        else:
            import_line = False

        # Extract imported names
        for m in re.finditer(r'import (\w+)', ln):
            imported.add(m.group(1))
        for m in re.finditer(r'from \.(\w+) import (.+)', ln):
            names_str = m.group(2)
            for name in re.findall(r'(\w+)', names_str):
                imported.add(name)

    # Find names used in code that are defined in sibling modules
    # Look for word tokens in function bodies (not in comments/strings)
    body = ''.join(lines)
    # Remove imports section
    body_clean = re.sub(r'^(from |import ).*', '', body, flags=re.MULTILINE)
    # Find all identifier-like words
    all_words = set(re.findall(r'\b([a-zA-Z_]\w*)\b', body_clean))

    missing = all_words - defined - imported - {
        'def', 'return', 'if', 'else', 'elif', 'for', 'while', 'in', 'not', 'and', 'or',
        'is', 'None', 'True', 'False', 're', 'Dict', 'List', 'Optional', 'int', 'float',
        'str', 'bool', 'set', 'tuple', 'dict', 'list', 'frozenset', 'range', 'len', 'max',
        'min', 'abs', 'sum', 'any', 'all', 'enumerate', 'zip', 'print', 'super',
        'Card', 'Effect', 'TriggerCondition', 'T', 'FrequencyRestriction',
        'ActivationSource', 'AtomEffect', 'MetaEffectType', 'CostAtom',
        'MaterialCondition', 'MaterialConditionType', 'MaterialRequirement',
        'ScopeCondition', 'SummonMaterialCondition', 'SummonOrigin',
        'RelationalConstraint', 'RelationalConstraintType', 'MonsterType',
        'SpellType', 'CardType', 'TargetType',
        'OptionalAlternativeActivationCost', 'ConditionalChoiceUpgrade',
        'ConditionalEffectGrant', 'ConditionalEffectAmplification',
        'AmplificationCondition', 'AmplificationConditionType',
        'TriggerConstraint', 'ScopeCondition',
        'spell_speed', 'timing_word', 'is_mandatory', 'is_quick_effect',
        'frequency', 'targeting', 'trigger_constraint',
        'build_compound_trigger', 'build_alternative_trigger',
        'parse_effect_parts', 'classify_trigger_subject',
        'restriction_duration', 'detect_rule_declaration', 'detect_trigger',
        'extract_atoms', 'extract_scope', 'extract_costs', 'extract_locks',
        'apply_legacy_fallback', 'detect_passive_meta_grant',
        'estimate_P_material',
    }

    # Check which missing words are exports from siblings
    need = set()
    for w in missing:
        if w in exports and exports[w] != modname:
            need.add((exports[w], w))

    if need:
        # Group by source module
        grouped = {}
        for src_mod, name in need:
            grouped.setdefault(src_mod, []).append(name)

        imports_to_add[modname] = grouped
        # Find the insertion point (after last import line)
        last_import_line = 0
        for i, ln in enumerate(lines):
            stripped = ln.strip()
            if stripped.startswith('from ') or stripped.startswith('import '):
                last_import_line = i
            elif not stripped and last_import_line > 0:
                continue
            elif last_import_line > 0 and not stripped.startswith('from ') and not stripped.startswith('import '):
                break

        new_imports = []
        for src_mod, names in sorted(grouped.items()):
            names_str = ', '.join(sorted(names))
            new_imports.append(f'from .{src_mod} import {names_str}\n')

        # Insert after last import
        lines[last_import_line+1:last_import_line+1] = ['\n'] + new_imports

        with open(fpath, 'w', encoding='utf-8') as f:
            f.write(''.join(lines))
        print(f"  {modname}: added imports from {list(grouped.keys())}")

# Summary
if not imports_to_add:
    print("All imports already resolved!")
else:
    total = sum(len(v) for v in imports_to_add.values())
    print(f"\nAdded {total} cross-import(s) across {len(imports_to_add)} module(s)")
