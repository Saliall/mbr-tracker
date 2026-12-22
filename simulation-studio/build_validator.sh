#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p validator/build/classes
core=src/com/saliall/simulationstudio
sources=("$core"/{Config,World,ImpactAudio,Scene,SceneWorld,ProjectBook,Templates,SceneEditor,Rule,RuleEngine,Appearance,Caption,SoundStyle,AudioMixer,Mechanics,MechanicsEngine,Optics,ScenarioJson,ScenarioCodec,BatchCodec,BatchBook}.java)
if command -v javac >/dev/null; then compiler=(javac); else compiler=(java -m jdk.compiler/com.sun.tools.javac.Main); fi
"${compiler[@]}" -encoding UTF-8 -source 8 -target 8 -Xlint:-options -d validator/build/classes "${sources[@]}" validator/com/saliall/simulationstudio/*.java
python3 - <<'PY'
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
root=Path("validator/build/classes")
with ZipFile("validator/build/scenario-validator.jar","w",ZIP_DEFLATED) as z:
    z.writestr("META-INF/MANIFEST.MF","Manifest-Version: 1.0\nMain-Class: com.saliall.simulationstudio.Validator\n\n")
    for p in sorted(root.rglob("*.class")):
        z.write(p,p.relative_to(root))
PY
