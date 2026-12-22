#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"
BT="$SDK/build-tools/34.0.0"
JAR="$SDK/platforms/android-34/android.jar"
test -f "$JAR"
mkdir -p build/classes build/dex build/test-classes build/test-dex build/core
javac -encoding UTF-8 -source 8 -target 8 -d build/core src/com/saliall/simulationstudio/{Config,World,ImpactAudio,Scene,SceneWorld,ProjectBook,Templates,SceneEditor,Rule,RuleEngine,Appearance,Caption,SoundStyle,AudioMixer,Mechanics,MechanicsEngine,Optics,ScenarioJson,ScenarioCodec,BatchCodec,BatchBook,TemplateFileReader,GenerationStudio,GenerationSearch}.java test/com/saliall/simulationstudio/{PhysicsTest,SceneTest,RuleTest,StudioTest,MechanicsTest,ScenarioTest,BatchTest,TemplateFileTest,GenerationTest,GenerationEffectsTest,GenerationBenchmark}.java
java -cp build/core com.saliall.simulationstudio.PhysicsTest
java -cp build/core com.saliall.simulationstudio.SceneTest
java -cp build/core com.saliall.simulationstudio.RuleTest
java -cp build/core com.saliall.simulationstudio.StudioTest
java -cp build/core com.saliall.simulationstudio.MechanicsTest
java -cp build/core com.saliall.simulationstudio.ScenarioTest
java -cp build/core com.saliall.simulationstudio.BatchTest
java -cp build/core com.saliall.simulationstudio.TemplateFileTest
# Headless scenario validator regression (no Android calls in the validator).
bash build_validator.sh
python3 validator/test_validator.py
mkdir -p build/evidence/generation
java -Xmx512m -cp build/core com.saliall.simulationstudio.GenerationTest
java -cp build/core com.saliall.simulationstudio.GenerationEffectsTest
java -Xmx512m -cp build/core com.saliall.simulationstudio.GenerationBenchmark build/evidence/generation
python3 content-lab/check_generation.py build/evidence/generation
# Content Lab fallback if the independent workflow is not permitted by GitHub.
if [[ -f content-lab/production/current.json && ! -f ../.github/workflows/kinetory-content-lab.yml ]]; then
  mkdir -p build/evidence
  python3 content-lab/test_quality.py --output build/evidence/content-lab-benchmark.json
  QUALITY_LOCK_SHA256='544e9b0f83a0983c3634681c7ed56fb1462aae38030e0214ba2c7e55f6a0fd3c' bash content-lab/ci_check.sh
fi
javac -encoding UTF-8 -source 8 -target 8 -classpath "$JAR" -d build/classes $(find src -name '*.java')
"$BT/d8" --min-api 29 --lib "$JAR" --output build/dex $(find build/classes -name '*.class')
"$BT/aapt" package -f -M AndroidManifest.xml -I "$JAR" -F build/unsigned.apk
(cd build/dex && zip -q -j ../unsigned.apk classes.dex)
"$BT/zipalign" -f 4 build/unsigned.apk build/aligned.apk
KEY="${SIM_KEYSTORE:-$HOME/.android/simulation-studio-debug.keystore}"
mkdir -p "$(dirname "$KEY")"
if [[ ! -s "$KEY" ]]; then
  if [[ "${SIM_REQUIRE_EXISTING_KEY:-0}" == 1 ]]; then echo "Missing legacy signing key; refusing incompatible APK"; exit 1; fi
  keytool -genkeypair -keystore "$KEY" -storepass android -alias androiddebugkey -keypass android -keyalg RSA -keysize 2048 -validity 10000 -dname 'CN=Simulation Studio Debug,O=Saliall,C=US'; fi
"$BT/apksigner" sign --ks "$KEY" --ks-pass pass:android --key-pass pass:android --out build/KINETORY-0.6.0.apk build/aligned.apk
"$BT/apksigner" verify --verbose build/KINETORY-0.6.0.apk
"$BT/aapt" dump badging build/KINETORY-0.6.0.apk | sed -n '1,10p'
javac -encoding UTF-8 -source 8 -target 8 -classpath "$JAR:build/classes" -d build/test-classes $(find androidTest -name '*.java')
"$BT/d8" --min-api 29 --lib "$JAR" --classpath build/classes --output build/test-dex $(find build/test-classes -name '*.class')
"$BT/aapt" package -f -M androidTest/AndroidManifest.xml -A scenarios -I "$JAR" -F build/test-unsigned.apk
(cd build/test-dex && zip -q -j ../test-unsigned.apk classes.dex)
"$BT/zipalign" -f 4 build/test-unsigned.apk build/test-aligned.apk
"$BT/apksigner" sign --ks "$KEY" --ks-pass pass:android --key-pass pass:android --out build/smoke.apk build/test-aligned.apk
# Existing workflow has fixed artifact paths. Alias contains manifest version 0.6.0.
cp build/KINETORY-0.6.0.apk build/SimulationStudio-0.5.1.apk
(cd build && sha256sum KINETORY-0.6.0.apk > KINETORY-0.6.0.apk.sha256 && sha256sum SimulationStudio-0.5.1.apk > SimulationStudio-0.5.1.apk.sha256)


