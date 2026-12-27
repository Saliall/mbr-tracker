# Техническая приёмка Unified Platform

- Исходная ветка development/astra-unified-platform, SHA c33d61c6b9b02def93dbc009fe2216d7b0a6809b.
- Рабочая ветка development/unified-technical-review; параллельная development/astra-final-ux исключена из изменений.
- 6 новых независимых субагентов gpt-6.2-astra, reasoning_effort ultra; координатор Dot.
- Отдельные ветки для направлений: development/review-trainer, review-context, review-matrix, review-transfer, review-storage, review-windows (префикс development/).
- Отчёты: docs/unified-technical-review/01-trainer.md … 06-windows.md.
- Каждый блок: независимая проверка и воспроизводимый пример → минимальное исправление → целевой тест → сохранённый коммит → координационная интеграция.
- Не менять CSS, визуальные сценарии, стабильный канал, исходные ветки; не добавлять функций. Только синтетика.
- Предыдущий Windows run 51995812828: source Qt обеих лабораторий прошёл, packaged EXE дошёл до window shown и завис на Qt timeout. Требуется причинная диагностика и повторная проверка упакованного EXE.
- Статус: работа начата, все шесть назначений запущены. Финальные результаты пока не подтверждены.

## Состояние после интеграции первых пяти блоков

- №1 [тренажёр](docs/unified-technical-review/01-trainer.md) 14514b4b4596e4e1f58aa18464e216103437e250. Гонка истории, стабильный Fold-фильтр, sizes-only контекст; 1326 физ. комбинаций и RNG.
- №2 [контекст](docs/unified-technical-review/02-context.md) 15a95ff876cb9a2df7d9dd06431fdef2e43550ac. Позиции, effective BB/границы, число игроков, стадия, несовместимые известные действия и старые привязки.
- №3 [матрицы](docs/unified-technical-review/03-matrix.md) 60ca82afcbcfbecfbefe59b42076834f90b865c0. Непокрытое наблюдение не подменяет сопоставленную когорту; 1326 физических комбинаций и 169 классов.
- №4 [передача](docs/unified-technical-review/04-transfer.md) d83a6061a18c1d2f2ccbafd70046525c9ac6b68d. Идентичность соперника, Escape, точная передача весов.
- №5 [хранилище](docs/unified-technical-review/05-storage.md) 6ea2447a0dcb3d361891b68be1fd482fa3d4c719. Блокировки чтения, индекс дистанции, большой снимок сессии, совместимость старых дополнений. На 200 000 ответов 73,60 → 1,17 мс (редкий), 141,95 → 0,12 мс (отсутствующий), миграция 201,46 мс в синтетическом Linux тесте.
- Конфликт Trainer.tsx разрешён сохранением обоих импортов и persistSession. Другие merge — автоматические; CSS не изменён.
- Интегрированный код: tsc, Vite, 62 JS (60 UI + 2 transport), 53 целевых Python; Qt trainer race, context (ранее прерванный), matrix, transfer — PASS. Дополнительный единый сквозной Qt и №6 Windows ещё в работе.
- Блок №6 диагностирует packaged timeout, отдельный run 52058343531. Не заявлять Windows-артефакт до успешного CI итогового SHA. Не трогать development/astra-final-ux.

## Полная интеграция и ожидаемая Windows-сборка

- №6 [Windows](docs/unified-technical-review/06-windows.md) e09ec07efb235cfecd05179d4bb6ce4e3a48daa2. На точном старом SHA 9c0934, Windows onefile, без задержки повторено: успешно 62/62 фаз, при закрытии writes=1, модальный диалог, ошибочный success до закрытия, внешний timeout. Контроль с задержкой подтвердил тот же механизм. Отдельно исправлен устаревший селектор возврата в Statistics; исправленный Windows кандидат №6 прошёл 66 фаз и штатно завершился.
- Итоговый исполняемый кандидат 7f3b43e77aa30acc4525ca74adda850f75edbf47; [Windows CI](https://github.com/Saliall/mbr-tracker/actions/runs/52058713920) запущен. Документация после сборочного SHA не меняет код.
- На объединённом коде нативный Linux Qt: unified platform PASS; trainer race, fold, sizes PASS; context, matrix, transfer PASS; 200 spots/200 answers через WebChannel, SQLite, JS PASS; замедленное реальное открытие библиотеки PASS 5,068 с. tsc/Vite, Node 62, Python targeted 53 PASS.
- Стабильная ветка 85c64315, integrated-labs 9c0934e, astra-unified-platform c33d61c не изменены; astra-final-ux развивается независимо. Изменений CSS нет.
- Windows финального кандидата: результат ожидается.
