#!/usr/bin/env python3
"""Only run in a separately authorized quality-system task, never during production."""
import hashlib,json
from pathlib import Path
lab=Path(__file__).resolve().parent;root=lab.parent
core="Config World ImpactAudio Scene SceneWorld ProjectBook Templates SceneEditor Rule RuleEngine Appearance Caption SoundStyle AudioMixer Mechanics MechanicsEngine Optics ScenarioJson ScenarioCodec BatchCodec BatchBook".split()
paths=[root/"build_validator.sh",*(root/"src/com/saliall/simulationstudio"/(n+".java") for n in core)]
paths+=list((root/"validator/com").rglob("*.java"))
paths += [lab/n for n in ("analyzer.py","criteria-v1.json","pipeline.py","verify_report.py","freeze_quality.py","test_pipeline.py","test_quality.py","ci_check.sh")]
paths+=sorted(p for p in (lab/"benchmarks").rglob("*") if p.is_file() and "__pycache__" not in p.parts and not p.name.endswith(".pyc") and not any(x in p.parts for x in ("out","results")))
for p in paths:
    if not p.is_file():raise SystemExit("Missing required quality source "+str(p))
lock={"version":1,"lab_version":"0.2.0","validator_version":"0.6.0-contentlab.1","files":{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(set(paths))}}
data=(json.dumps(lock,indent=2,sort_keys=True)+"\n").encode()
(lab/"quality-lock.json").write_bytes(data)
(lab/"quality-lock.sha256").write_text(hashlib.sha256(data).hexdigest()+"  quality-lock.json\n")
print("Quality lock SHA-256:",hashlib.sha256(data).hexdigest(),"files:",len(paths))
