#!/usr/bin/env bash
# Completes independent lanes even when a peer records differences (exit 1).
# All parameters are concrete paths. New output only. capture.py must already have finished.
set -u
C="$(cd "$(dirname "$0")" && pwd)"
P="$1"; F="$2"; A="$3"; O="$4"; QPY="$5"; G="$6"
mkdir -p "$(dirname "$O")"; mkdir "$O" || exit 2
run(){ local key="$1"; shift; "$@" >"$O/$key.log" 2>&1; local rc=$?; echo "$rc" >"$O/$key.rc"; }
run primary python "$C/diff.py" --actual "$A" --stats "$F/audit3/stats/expected/hand_player.csv.gz" --math "$F/audit3/math/frozen/hands.jsonl.gz" --out "$O/primary" &
run ev python "$C/ev_diagnose.py" --actual "$A" --math "$F/audit3/math/frozen" --out "$O/ev" &
run decisions python "$C/decision_capture.py" --root "$F" --gate "$G" --product "$P" --actual "$A" --stats "$F/audit3/stats/expected" --out "$O/decisions" &
run qt env QT_QPA_PLATFORM=offscreen QTWEBENGINE_DISABLE_SANDBOX=1 QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu "$QPY" "$C/qt_capture.py" --root "$F" --gate "$G" --product "$P" --actual "$A" --language ru --out "$O/qt-ru.json" &
for i in 0 1 2 3; do
  run "sets$i" python -u "$C/selection_diff.py" --root "$F" --gate "$G" --product "$P" --actual "$A" --selections "$F/audit3/sets/frozen-v2/selections.jsonl.gz" --out "$O/sets$i" --shards 4 --shard "$i" &
done
run evsets python "$C/selection_diff.py" --root "$F" --gate "$G" --product "$P" --actual "$A" --selections "$F/audit3/sets/frozen-ev-v2/selections.jsonl.gz" --out "$O/evsets" &
wait
run surfaces python "$C/surface_diff.py" --sets "$F/audit3/sets/frozen-v2" --math "$F/audit3/math/frozen" --stats "$F/audit3/stats/expected" --actual "$A" --qt "$O/qt-ru.json" --out "$O/surfaces"
for l in "$O"/*.rc; do echo "$(basename "$l") = $(cat "$l")"; done
python - "$O" <<'PY'
import json,pathlib,sys
p=pathlib.Path(sys.argv[1])
for k in ('primary','ev','decisions','sets0','sets1','sets2','sets3','evsets','surfaces'):
 assert json.loads((p/k/'summary.json').read_text()),k
assert json.loads((p/'qt-ru.json').read_text())['rendered']
PY
