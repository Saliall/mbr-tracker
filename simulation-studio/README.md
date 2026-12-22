# KINETORY 0.5.4 — импорт JSON из файла

Вкладка «Импорт шаблона»: «Из файла» открывает системный Android Storage Access Framework. Поддержаны одиночные V1 JSON, пакеты до десяти сцен и прежний буфер обмена, строгий UTF-8 и предел размера. JSON также можно открыть/поделиться через приложения, передающие content URI с разрешением чтения. Широкого доступа к хранилищу нет. Content Lab остаётся автономным в content-lab/.

---

# KINETORY 0.5.3 — Batch Studio

Локальный редактор 2D-физики и пакетное производство вертикальных видео. Новое название и цветовая схема; application ID и подпись остались прежними, библиотека проектов не мигрируется. Вкладка «Пакеты»: вставка JSON, сетка, редактирование с сохранением обратно, выбор сцен, очередь в foreground service. Видеофайлы пакета — Movies/KINETORY; классический одиночный экспорт сохраняет прежний путь. После принудительной остановки незавершённые задания предлагаются к повторному запуску, автоматического фонового старта нет. Готовые файлы не рендерятся повторно, имя связывает видео с пакетом/номером/ревизией. Сохранение очереди атомарно; если процесс погиб после публикации, готовый результат находится по точному имени в собственной галерее. При нехватке места или ошибке отдельной сцены очередь продолжает следующие задачи. На Android 13+ разрешение уведомлений требуется для отображения системного уведомления; без него ОС может скрыть уведомление, экспорт всё равно работает в foreground service.

Документы: SCENARIO_SPEC.md, SCENARIO_VALIDATOR.md; пакет-пример batches/KINETORY-example-10.json. Сборка: bash build.sh. Из-за фиксированного имени существующего CI-артефакта build/SimulationStudio-0.5.1.apk является копией KINETORY-0.5.3.apk (проверять manifest 0.5.3). Старый 0.5.1 APK хранится только как неизменяемая подписанная тестовая контрольная точка в androidTest/fixtures; это необходимо для реальной проверки обновления в существующем CI, не входит в новый APK.

---

# Simulation Studio 0.5.0
Standalone Android app, same application ID/signing key, Android 10+. Independent of Desert Ninja.
- Scene formats v1 (0.2), v2 (0.3), v3 (0.4), v4 (0.5) read by current app; original 0.1 preferences migrate automatically. Projects are stored locally. Rules and visuals are serialized per scene.
- Edit the object list or tap the canvas; drag/pinch; precise settings, undo/redo. Rules use a selectable source, second collision participant, target, type/group/ID, up to two conditions (AND/OR), delay and chance. Event application is deferred outside collision iteration. Scene count is threshold crossing. User-defined region is circular. Rule CREATE/MULTIPLY is bounded. Existing legacy ring exit reproduction retained to preserve exact behavior.
- Visual studio: per-object gradient, outline, layered glow, opacity, trails, impact rings, hue cycle; background gradient, editable captions with {balls}, {objects}, {time}, {counter}, {gravity}; palettes and named style presets. Sound presets, note sequence, WAV PCM 16-bit mono/stereo import (up to 24 MB, 60s converted to 48k mono), background loop. Sound limit eight voices/tick and PCM clipping guard; background has independent gain.
- Five physical special object classes: optical ray source, ball/particle generator, radial/directional/gravity field, paired portal, entry speed zone. Reflect/split/absorb on regular shapes; ray paths are idealized geometric optics, arcs use their centerline. Bounded 32 sources, 256 segments, max 32 reflections. Fields/portals/zones are circular; portals require explicit destination; only dynamic objects move. Destruction uses configurable hit-strength damage. Existing solid geometry/240 Hz remains. No continuous collision solver; very small/fast geometry can tunnel. Preview audio buffers up to 60s, export 1–60s.
- Fifteen editable templates. All use the same scene objects and behavior rules.
- Offline MP4 H.264 + AAC 1080×1920, 30/60 FPS, no UI. Android codec support depends on device; no external network needed.
- CI: original physics tests + RuleTest, StudioTest, MechanicsTest; Android emulator upgrade and exports, ffprobe independent verification. See Actions. No game files changed.

## KINETORY 0.6.0 — Generation Studio

Offline deterministic recipe generators: escape, destruction, fill, color territory, races, causal chains, optics, seamless ring cycles. One bounded serial candidate search uses the actual fixed-step physics; optional idle heuristic; mandatory goal and safety checks. Collection metadata (recipe, version, seed, lineage, title/description, favorites, bounded history) stored separately from existing project files. Virtualized Android GridView with one preview worker and at most three active worlds. Generated internal collections allow up to 100 scenes, with existing foreground serial export; imported JSON remains limited to ten. Editor reuse, additional variations with locked recipe parameters, local presets and copyable YouTube metadata.

Generation tests: compile JVM tests with build.sh; GenerationBenchmark uses fixed independent seeds; check_generation.py reruns representative accepted cases using the headless validator and Content Lab without altering criteria. Legacy Content Lab's survival-based versus profile is not a color-territory evaluation, so final tile ownership is independently checked. Generated scenes are technically filtered, not artistically certified. Existing project/JSON schemas are unchanged; large internal collections cannot be read by older versions whose internal batch limit was ten. APK/application ID/signature unchanged except version 0.6.0/9.
