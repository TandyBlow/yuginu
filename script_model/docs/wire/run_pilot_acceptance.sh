#!/usr/bin/env bash
# 一键复跑 closure pilot 验收（closure-pilot-delivery.md §五，可执行版）。
#
# 用法（仓库根，或任意路径）：
#   SCRIPT_MODEL_LUA_ZIP=/path/script.zip bash script_model/docs/wire/run_pilot_acceptance.sh
#   bash script_model/docs/wire/run_pilot_acceptance.sh /path/script.zip
#   bash script_model/docs/wire/run_pilot_acceptance.sh /path/script.zip --smoke
#
# 默认按冻结源身份执行：zip 的 SHA-256 必须等于 $PIN_ZIP_SHA，否则直接退出 2
# （不接受“差不多的源”，也不产生任何验收结论）。
# --smoke 只用于验证管线本身能跑通，跳过源身份闸与数字闸，产物带 SMOKE 标记，
# 且绝不计入验收。
#
# 退出码：0=全部通过；1=有阶段失败；2=输入/前置条件不满足（含源身份不符）。
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
PIN_ZIP_SHA="daeb84794eb19d3191d24ae657e980445f76fa823cb07b2855a15c04214b39ef"
EXPECTED_ENTRIES="13226"

ZIP="${SCRIPT_MODEL_LUA_ZIP:-}"
SMOKE=0
for arg in "$@"; do
  case "$arg" in
    --smoke) SMOKE=1 ;;
    *) ZIP="$arg" ;;
  esac
done

fail() { printf '[FAIL] %s\n' "$1"; exit "${2:-2}"; }

[ -n "$ZIP" ] || fail "缺少源包：设置 SCRIPT_MODEL_LUA_ZIP 或传入 script.zip 路径"
[ -f "$ZIP" ] || fail "源包不存在：$ZIP"
ZIP="$(cd "$(dirname "$ZIP")" && pwd)/$(basename "$ZIP")"
export SCRIPT_MODEL_LUA_ZIP="$ZIP"
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
PY="${PYTHON:-python3}"
command -v "$PY" >/dev/null || fail "找不到 python3"

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
LOG="$ROOT/script_model/_out/acceptance/$STAMP"
mkdir -p "$LOG"

ACTUAL_SHA="$("$PY" - "$ZIP" <<'PY'
import hashlib, sys
print(hashlib.sha256(open(sys.argv[1], 'rb').read()).hexdigest())
PY
)"
ENTRIES="$("$PY" - "$ZIP" <<'PY'
import sys, zipfile
print(len(zipfile.ZipFile(sys.argv[1]).namelist()))
PY
)"
echo "zip      : $ZIP"
echo "sha256   : $ACTUAL_SHA ($ENTRIES entries)"
echo "log      : $LOG"

EXTRA=()
if [ "$SMOKE" = "1" ]; then
  echo "MODE     : SMOKE —— 不校验冻结源身份，结果不计入验收"
  echo "smoke-only: not acceptance" > "$LOG/MODE"
  EXTRA=(--expect-build-zip-hash "$ACTUAL_SHA")
elif [ "$ACTUAL_SHA" != "$PIN_ZIP_SHA" ]; then
  fail "源身份不符：期望 $PIN_ZIP_SHA（$EXPECTED_ENTRIES 条目），实测 $ACTUAL_SHA（$ENTRIES 条目）。换正确 zip，或加 --smoke 只验证管线" 2
else
  echo "MODE     : ACCEPTANCE（冻结源身份一致）"
  echo "acceptance" > "$LOG/MODE"
fi

STATUS=0
stage() {  # stage <名字> <命令...>
  local name="$1"; shift
  printf '[....] %s\n' "$name"
  if "$@" > "$LOG/$name.log" 2>&1; then
    printf '[PASS] %s\n' "$name"
  else
    printf '[FAIL] %s  (日志: %s)\n' "$name" "$LOG/$name.log"
    tail -n 15 "$LOG/$name.log" | sed 's/^/       /'
    STATUS=1
  fi
}

cd "$ROOT" || fail "无法进入仓库根：$ROOT"

# 1) 建库 → 2) v8 导出 → 3) 完整性总账 → 4) closure pilot
# （总账的输入闸要读 export_v8/atoms.jsonl，所以 v8 必须先于 total）
if [ "${SKIP_CONVERT:-0}" = "1" ] && [ -f "$ROOT/script_model/_out/v2.sqlite3" ]; then
  printf '[SKIP] 01-convert（SKIP_CONVERT=1，复用现有 v2.sqlite3）\n'
else
  stage 01-convert "$PY" -m script_model.cli convert \
    --zip "$ZIP" --db "$ROOT/script_model/_out/v2.sqlite3" --workers "${WORKERS:-8}"
fi
stage 02-export-v8 "$PY" -m script_model.cli wire-export-v8 \
  --db "$ROOT/script_model/_out/v2.sqlite3" \
  --out "$ROOT/script_model/docs/wire/export_v8" ${EXTRA[@]+"${EXTRA[@]}"}
stage 03-completeness "$PY" -m script_model.cli wire-completeness \
  --db "$ROOT/script_model/_out/v2.sqlite3" \
  --out "$ROOT/script_model/_out/completeness_fix_f40264b" --lua-zip "$ZIP" \
  ${EXTRA[@]+"${EXTRA[@]}"}
stage 04-closure "$PY" -m script_model.cli wire-closure \
  --out "$ROOT/script_model/_out/closure_pilot_p1"

# 5) §五 五件核验器 + 双跑 + 30 键抽审
stage 05-rows "$PY" script_model/docs/wire/verify_closure_rows.py
stage 06-replay "$PY" script_model/docs/wire/verify_closure_replay.py
stage 07-fidelity "$PY" script_model/docs/wire/verify_closure_fidelity.py
stage 08-independent "$PY" script_model/docs/wire/verify_closure_independent.py
stage 09-determinism "$PY" script_model/docs/wire/verify_closure_determinism.py
stage 10-source-review "$PY" script_model/docs/wire/verify_closure_source_review.py

# 6) 数字闸：只认交付文档 §三 的冻结口径
if [ "$SMOKE" = "1" ]; then
  printf '[SKIP] 11-numbers（SMOKE 模式不判数字）\n'
else
  printf '[....] 11-numbers\n'
  if "$PY" - "$ROOT/script_model/_out/closure_pilot_p1" > "$LOG/11-numbers.log" 2>&1 <<'PY'
import json, pathlib, sys
out = pathlib.Path(sys.argv[1])
run = json.loads((out / 'closure_run.json').read_text(encoding='utf-8'))
want = {'root_cards': 8, 'cards_closed': 8, 'cards_audit_failed': 0,
        'domains_closed': 4, 'claimed': 342, 'unclaimed': 0,
        'root_total': 272, 'root_open': 267, 'root_base': 5,
        'domain_keys': 75, 'base_pass': 5, 'base_fail': 0}
got = run['counts']
bad = {k: (v, got.get(k)) for k, v in want.items() if got.get(k) != v}
print('counts:', json.dumps(got, ensure_ascii=False, sort_keys=True))
print('exit_code:', run['exit_code'])
if bad:
    print('mismatch (want, got):', bad)
    sys.exit(1)
print('numbers match §三')
PY
  then
    printf '[PASS] 11-numbers\n'
  else
    printf '[FAIL] 11-numbers  (日志: %s)\n' "$LOG/11-numbers.log"
    tail -n 15 "$LOG/11-numbers.log" | sed 's/^/       /'
    STATUS=1
  fi
fi

if [ "$STATUS" = "0" ]; then
  echo "RESULT   : PASS"
else
  echo "RESULT   : FAIL（看 $LOG 下各阶段日志）"
fi
exit "$STATUS"
