#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build/evidence
adb install -r build/legacy/SimulationStudio-0.1.0.apk
adb shell am start -W -n com.saliall.simulationstudio/.MainActivity
adb shell am force-stop com.saliall.simulationstudio
adb shell run-as com.saliall.simulationstudio mkdir -p shared_prefs
# Seed synthetic settings in the actual 0.1.0 app's standard SharedPreferences.
adb shell 'run-as com.saliall.simulationstudio sh -c "cat > shared_prefs/scene-v1.xml"' <<'XML'
<?xml version='1.0' encoding='utf-8' standalone='yes' ?>
<map>
<int name="count" value="1" />
<int name="radius" value="240" />
<int name="gap" value="0" />
<float name="speed" value="1000.0" />
<float name="gravity" value="0.0" />
<int name="seconds" value="2" />
<int name="fps" value="30" />
<long name="seed" value="7" />
</map>
XML
# Sequential genuine APK upgrade, retaining existing application data.
for version in 0.2.0 0.3.0 0.4.0 0.5.0; do
  adb install -r "build/legacy/SimulationStudio-$version.apk"
  adb shell am start -W -n com.saliall.simulationstudio/.MainActivity
  adb shell input keyevent KEYCODE_HOME
  sleep 1
  adb shell am force-stop com.saliall.simulationstudio
done
base64 -d androidTest/fixtures/SimulationStudio-0.5.1.apk.b64 > build/legacy/SimulationStudio-0.5.1.apk
echo "f0e5dbdac0a082a4d9e843f35249684a5417ff3faa89d0d6c949558ad922dd12  build/legacy/SimulationStudio-0.5.1.apk" | sha256sum --check
adb install -r build/legacy/SimulationStudio-0.5.1.apk
adb shell am start -W -n com.saliall.simulationstudio/.MainActivity
adb shell am force-stop com.saliall.simulationstudio
base64 -d androidTest/fixtures/KINETORY-0.5.3.apk.b64 > build/legacy/KINETORY-0.5.3.apk
echo "47d5876fa0fe618d772436eabd2d1baf9ef9489936dab1106b064cfe19bfa519  build/legacy/KINETORY-0.5.3.apk" | sha256sum --check
adb install -r build/legacy/KINETORY-0.5.3.apk
adb shell am start -W -n com.saliall.simulationstudio/.MainActivity
adb shell am force-stop com.saliall.simulationstudio
base64 -d androidTest/fixtures/KINETORY-0.5.4.apk.b64 > build/legacy/KINETORY-0.5.4.apk
echo "89e33f92dccfc5a381ead789cb7ac8e499c8d09213051060e7a50a29f3ce20e0  build/legacy/KINETORY-0.5.4.apk" | sha256sum --check
adb install -r build/legacy/KINETORY-0.5.4.apk
adb shell am start -W -n com.saliall.simulationstudio/.MainActivity
adb shell am force-stop com.saliall.simulationstudio
adb install -r build/KINETORY-0.6.0.apk | tee build/evidence/upgrade.txt
adb shell pm grant com.saliall.simulationstudio android.permission.POST_NOTIFICATIONS
adb shell dumpsys package com.saliall.simulationstudio | grep -m1 versionName | tee -a build/evidence/upgrade.txt
adb install -r -t build/smoke.apk
adb shell am instrument -w -r com.saliall.simulationstudio.test/com.saliall.simulationstudio.Smoke | tee build/evidence/instrumentation.txt
if ! grep -q SIMULATION_SMOKE_OK build/evidence/instrumentation.txt; then
  adb logcat -d -t 2000 > build/evidence/failure-logcat.txt
  adb exec-out screencap -p > build/evidence/failure.png || true
  # Preserve only evidence actually written before a later assertion failed.
  for f in generation-grid.png generation-export.png generation-similar.png generation-metrics.txt generated1.mp4 generated2.mp4; do
    if ! adb exec-out run-as com.saliall.simulationstudio cat files/$f > build/evidence/$f 2>/dev/null || ! test -s build/evidence/$f; then rm -f build/evidence/$f; fi
  done
  exit 1
fi
adb logcat -d -s SimulationStudio:I KINETORY:I > build/evidence/codec-log.txt
for f in studio-ui.png studio-export.png studio-editor.png smoke30.mp4 smoke60.mp4 mixed30.mp4 expanded60.mp4 studio-advanced.png template-error.png template-import.png template-preview.png imported60.mp4 batch-grid.png batch-queue.png batch-metrics.txt file-import.png file-import-result.txt generation-grid.png generation-export.png generation-similar.png generation-metrics.txt generated1.mp4 generated2.mp4 $(printf "batch%02d.mp4 " {1..10}); do
  adb exec-out run-as com.saliall.simulationstudio cat files/$f > build/evidence/$f
  test -s build/evidence/$f
done


