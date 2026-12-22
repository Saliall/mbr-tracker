#!/usr/bin/env bash
# Existing-workflow fallback and reusable CI entrypoint. Does not modify locked files.
set -euo pipefail
cd "$(dirname "$0")/.."
PACKAGE=""; OUT="build/evidence/content-lab"
if [[ $# -ge 1 ]]; then PACKAGE="$1"; fi
if [[ $# -ge 2 ]]; then OUT="$2"; fi
if [[ -z "$PACKAGE" ]]; then
  PACKAGE=$(python3 - <<'PY'
import json
from pathlib import Path
p=Path("content-lab/production/current.json")
name=json.loads(p.read_text())["package"]
if not isinstance(name,str) or "/" in name or "\\" in name or name in (".","..") or not name.endswith(".json"):raise SystemExit("Invalid production pointer")
print(str(p.parent/name))
PY
)
fi
python3 - "$PACKAGE" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1]).resolve();r=Path("content-lab/production").resolve()
assert r in p.parents and p.is_file() and p.suffix==".json" and not p.name.endswith(".meta.json"),"Invalid production package"
PY
LOCK_EXPECTED=$(cut -d' ' -f1 content-lab/quality-lock.sha256)
if [[ -v QUALITY_LOCK_SHA256 ]]; then LOCK_EXPECTED="$QUALITY_LOCK_SHA256"; fi
python3 content-lab/pipeline.py "$PACKAGE" --out "$OUT" --expected-lock-sha "$LOCK_EXPECTED" --require-all
python3 content-lab/verify_report.py "$OUT"
