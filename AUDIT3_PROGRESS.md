# Этап III — журнал восстановления

Исходная ветка dot/commercial-audit-2: baa2d82415a1046dcf1b672ed89676cf6e9152fd. Тег audit.2: 20d3137c73da2ed1cf0bd9b43accb8b895fa8ade. Задание: AUDIT3_TASK.md (дословно). Рабочая ветка dot/commercial-audit-3. Не менять прошлые версии.

## Стадии
- [x] Сохранено исходное задание и контрольная точка.
- [ ] Независимое формирование синтетической базы и моделей; freeze SHA-256 и коммиты до любого сравнения.
- [ ] Независимая проверка валидности, затем штатный импорт и сравнение.
- [ ] Классификация расхождений, регрессии, повтор полного прогона, независимая приёмка.
- [ ] Windows сборка, PDF, релиз.

Частичные результаты сохранять в audit3/<роль> и ветках dot/audit3-<роль>. Независимые эталоны не используют исходники продукта, прежние оракулы или данные его выполнения; доступен только перечень возможностей и формат HH. Никаких реальных архивов/секретов. Не объявлять невыполненное проверенным.

## Контрольная точка A — запуск
Проверено: исходный тег 20d3137c и ветка baa2d824 различаются только отчётными материалами; версия в package.json 0.3.0-beta.1-audit.2. SHA256 дословного задания: 0c41f76dd54e695cd0dfbc47e235f1cb7965095526e8ce1213f39696585d4e88.

Все 6 отдельных агентов запущены фактически gpt-6.2-astra / ultra; полный AUDIT3_TASK.md доступен каждому напрямую. Изолированные ветки от 2bd71002:
- dot/audit3-generator — корпус и генератор
- dot/audit3-stats — статистика
- dot/audit3-math — математика и финансы
- dot/audit3-sets — аналитические выборки
- dot/audit3-compare — инвентаризация/фактический экспорт и сравнение (затвор: только после freeze)
- dot/audit3-qa — независимая валидация и приёмка

QA независимые правила 4126409ab74183459e758f45e4c4e055fc99a990; stats независимые определения b3b855501d0037e6547414c30753e29b0d6dcd89. Фактическое сравнение ещё не начато. Предварительный регресс audit.2 запускается без синтетического корпуса.

## Контрольная точка B — контроль baseline и протоколы
- Изолированная чистая копия audit.2: Python 3.12.16; native g++ -O3 -std=c++17 -shared -fPIC equity.cpp -o equity.so; requirements-dev.txt; `python -m pytest --benchmark-disable -q` — 590 passed, 16 subtests passed (60.34s); Node 24.24: 14/14; TypeScript, vite build, popup totals, локализация PASS; локальный native package-smoke (не Windows exe) version audit.2, equity=0.5, preflop digest fc0cd21d…fcc1.
- math prereg cb64782dc2528e7d7594e1736a95711f66bd8b42; sets prereg b19a4f5ea4457d8983be2a02a2230b27f93596c0; compare names-only inventory 99dd1b386bfb8b4ff3c68a79e23307ad53f67d1f (273 surfaces, 57 stats). Генератор/валидатор формируют корпус независимым образом; математические оракулы не получают фактических результатов. Затвор сравнения закрыт.

## Контрольная точка C — предварительный синтетический прогон (ещё НЕ freeze)
- QA independent validator 50def1616002d8885bff8cbd8c0c5f4d9c2cfd3f; 6 tests, 13 deliberate invalid cases identified. Preliminary generator defect BR853000050074 (mismatched kicker / spurious tie) found by independent validator and returned to generator before any tracker comparison. Generator also independently identified 28 mandatory-showdown visibility anomalies; correction before freeze. These are generator defects, NOT tracker findings.
- stats 5613837692e9e82322772373d174b97e05a73288, all 57 named counters independently modeled, primary and alternate semantics; 9 manual tests passed.
- sets 2db89e63b90f5a6a0ebc8b01a3be1056caac6a7f, 8 tests, pilot 80 hands/5 summaries, 1142 query keys; candidate run only.
- math 86cfaff546595f46ee87f71117fa7dfbee6b49bc: provisional 10,000 + 615 summaries, 429,416,169 exact board completions after caching (15.46s), nine math tests, exhaustive five-card category counts 2,598,960 and 20,000 seven-card best-of-21. 248 null (239 subsequent folds, 9 unknown holes); no product results used. Final results await frozen corpus.
- compare 7463e408acc26e03170545e6fa9737f070e79f79, native filter/bridge harness, gate closed.

## Контрольная точка D — восстановление после сброса компьютера
Около 17:17 UTC внешний исполнитель сменился; временные каталоги исчезли. Исходные независимые реализации сохранены GitHub; шесть агентов восстанавливают их без повторного проектирования. Пишущий scratch снова доступен подтверждённой проверкой. Генератор cbeb19a869ddb61559a69c0a1e2f88e53ae05224 (исправление G-01 и исходный контрпример). Статистик обнаружил 4 недопустимых рейза без оппонента, способного доплатить; QA проверил промежуточные 43 920 раздач, включая свидетелей неприсланных столов, 615 ранжирований, и добавляет соответствующее правило. Оракул stats корректирует короткий обязательный BB, 7 HUD событий, ручная регрессия в 8386981622215b8e6006f84b257e49d4b0495f12. Все цифры до окончательного corpus freeze являются предварительными. Затвор закрыт, фактического прогона приложения по корпусу НЕ было. Возобновлять по этим коммитам; после QA с окончательным corpus получить независимые расчёты и committed SHA.

## Контрольная точка E — независимая валидация final candidate full4
QA b34fecf987d67eb9c3d1e8ff9f08564d28b8f5fc, audit3/qa/full4-validation.json: 10 000 уникальных видимых HH, отдельно 33 681 off-camera свидетельства, 612 турнирных сводок с полным порядком/стеками, 143 masked witnesses; 0 ошибок валидатора. HH SHA256 873ad703bd795a6018fc8a2067a9180e072252336cacf96d332f7c51a58efa6b. 6378 Rush, 3622 Final, 4617 уникальных сигнатур действий, 1977 побочных банков, 55 odd chip, 400 коротких рейзов; 432 видимых вскрытия с неполным раскрытием физически осуществимы (свидетельство не используется при расчёте EV). Generator a186219a, публикует байты. Независимые оракулы пересчитывают full4. Фактическое сравнение ещё не разрешено, ожидаются committed expected results.

## Контрольная точка F — freeze / re-freeze до запуска продукта
Все исходные оракулы, exact corpus, ожидаемые результаты и SHA реально сохранены: generator 3f62f33ccd3d0c621fa0fc674d451878553eddfa (+ inventory 963d8b0a), stats 13eae7e0dd5ed9ba2337f2d139b8823309071ca8, math 5d6ce360911d128ea5d532f2a9381c1432f3035a (+ RU  b95410ec), sets V1 218a83e422670fa74ea3d1a33ddd08d313869fb1, QA 08ee400d358ead35e18b3444b39135cad4058036. Exact stat dimensions 47,311 player × hand; 126,336 decisions; 1,090,968 denominator rows; all 57 metrics Hero opportunities. Math 13,166 pot layers, +90,000 chips, BB/100 +9.8534083; 612 summary $4791.75→$5985.49, +$1193.74; independent EV identified 9708 of10000 under primary model. Sets 1787 base queries and 94 EV queries, 40,000 graph points, 103 vs 205 session groups; 1,178,048 ordered base ID occurrences. Independent QA 494,873 cross-checks and 22 EV spots.
Gate initially committed 55833327, then PAUSED before any native run after QA found forced BB all-in source V1 bug (BR853002190074, BR853002390067): positive/negative filters four sets changed, profile own_allin 299 fields in 296 hands. No tracker actual exposed. V1 preserved; sets V2 committed ea983c409c076b52f34140732b5b5a14c84f610c, documentation 0286b635; manifest V2 937293cd…cab5, EV d22f362f…7b96ce. QA 56bbe91308e5e0f19e7f18137cc860f0bb627867 1424 exact query sets including order + 47311×7 fields, 40k×5 graph values, both session definitions pass. Reauthorized comparison 94eed77949e731746c927f5e330c63ff2315c770; compare must commit machine gate and preserve actual baseline. Six roles' initial artifacts merged to working branch 7274b83a; latest V2 and comparison will be merged subsequently. No product fixes yet.
