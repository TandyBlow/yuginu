"""一次性验证：全 scorer 包模块 import 扫描（找 NameError 等顶层错误）"""
import os
import sys
import importlib

sys.path.insert(0, 'scorer')

failed = []
total = 0
for root, dirs, files in os.walk('scorer'):
    dirs[:] = [d for d in dirs if d != '__pycache__']
    rel = os.path.relpath(root, 'scorer')
    pkg = rel.replace(os.sep, '.')
    for fn in sorted(files):
        if not fn.endswith('.py') or fn.endswith('.bak'):
            continue
        if fn.startswith('_tmp') or fn.startswith('audit_') or fn.startswith('scan_'):
            continue  # 一次性/入口脚本跳过
        mod = f"{pkg}.{fn[:-3]}" if pkg != '.' else fn[:-3]
        total += 1
        try:
            importlib.import_module(mod)
        except Exception as e:
            failed.append((mod, f'{type(e).__name__}: {e}'))

for m, e in failed:
    print(f'FAIL {m}: {e}')
print(f'{total - len(failed)}/{total} 模块 import 通过, {len(failed)} 失败')
