# Постоянный тестовый канал MBR Tracker

- Исходная UX ветка development/astra-usability-refinement @ d1bca49eca1a035db2846140c7292f415df82c23.
- Предыдущая интегрированная development/unified-final @ 90d8d9c13359877993e141ae0689989da5b82ed8; Windows сборка c348df6b21144839953531d99bb8bea99d556df4.
- Новая development/test-channel. Стабильный канал и исходные ветки не менять. Пользовательские данные не трогать; миграция и её проверка на синтетических копиях. Проверить перенос архивов, библиотек, истории, настроек; безопасное обновление и возможность доступа обычному пользователю без секретов; целевой аудит последних UX изменений. Сохранять отдельные контрольные коммиты и реальные Windows доказательства. Пока результаты не подтверждены.

## Интеграционные контрольные точки
- main: 79ff0e71e1aa1b3f71ddd355a9fbe81607b0e522. Исходные ветки в начале проверены через ls-remote; только ветка test-channel и изолированные агентские ветки изменяются.
- Исходная UX-регрессия локально: TypeScript pass, 64 Node tests, 683 pytest +16 subtests (66,75 с). Updater: 12 целевых unittest/pytest pass.
- Updater merge 6906f77d9be64b94294d5f948cd66d7758cd4563, исходный 83bde896f57d7f6de4226a97414e100361913c23. [Изолированный канал](docs/test-channel/updater.md).
- Migration merge 47970b29cc958b0a106c2ecb17a27dc8f1d11ef5, исходный 506a061a2013d7ba8ba87f3664bbd8ffb90ea704. [Профиль](docs/test-channel/migration.md). desktop.py объединён без текстовых конфликтов.
- Analytics merge 0afd06d94de7466d05a19116b77d0952f2ae6002, исходный 1af6cd1c33bd4f828efde8692c4da5f6436caba3. [Проверка](docs/test-channel/analytics.md).
- Следующий шаг: merge Windows 5bbb5b9fc2d9834c0ec776cf3eee253b67e93df3 и проверка CI. Обновление упакованного EXE и выпуск ещё НЕ подтверждены, локальные итоговые тесты продолжаются.

## Объединённый кандидат
- Windows merge 0d80d13e5a0e6766f302064b4fdbb47936a5fc16 (5bbb5b9fc2d9834c0ec776cf3eee253b67e93df3). Первоначальный [run 52096359461](https://github.com/Saliall/mbr-tracker/actions/runs/52096359461) завершился до запуска jobs: дублирование YAML-шага из-за обработки подстановки. Исправление только workflow a9b6c97fb8ebe481bdee5cdf315e3d05e6c18acc, итоговый SHA сборки 79af86f39564831dbd07a3f4fdd37365e7a12e78; [run 52096498757](https://github.com/Saliall/mbr-tracker/actions/runs/52096498757) выполняется, релиз ещё не подтверждён.
- На объединённом продуктовом дереве Linux: TypeScript pass, Vite 2338 modules pass; Node UI+transport 64/64; popup oracle и локализация pass; 689 pytest +16 подтестов (84,60 с); unittest adapter 6/6; default Ruff pass. Дополнительный Ruff E9/F обнаружил два неиспользуемых импорта в исключительно тестовых файлах (os в tests/test_test_channel_profile.py и sqlite3 в tools/windows_test_channel_smoke.py), продуктовых ошибок нет; не меняли сборочный SHA во время CI. Проверка synthetic only.

- Windows run 52096498757: базовый packaged smoke выполнил 57 фаз и штатно закрылся, однако требование полного набора закономерно не пройдено: условие старого smoke проверяло строку integrated-labs в версии. Исправление 13f9f245422b1105e351f63086afd768e6035961 добавляет test-channel в два scope-условия; не снижает порог проверок. Merge c44bb06cc5d6fd53877dfc564494e73dbd925e18, [run 52097159866](https://github.com/Saliall/mbr-tracker/actions/runs/52097159866) ожидает исполнения; выпуск не подтверждён.
