# MBR Tracker · развитие аналитики

Рабочая ветка `development/astra-ultra`. База `dot/commercial-audit-3`, [54bbbdf3c1b26599f955973d20feaa9e3fe7e497](https://github.com/Saliall/mbr-tracker/commit/54bbbdf3c1b26599f955973d20feaa9e3fe7e497), версия `0.3.0-beta.1-audit.3`. Независимая проверка [0bf9f33](https://github.com/Saliall/mbr-tracker/tree/0bf9f33f4e912471947a378589eacc28bad0d527) добавляет материалы к этой базе. RC и UIUX.2 предшествуют ей.

## Возобновление

Создана экспериментальная ветка, сохранение через GitHub с проверкой HEAD. Цель работы — сократить путь от открытия базы до разбора повторяющихся решений в MBR. Следом изучить ограничения FINDINGS, путь от фильтров до раздач и существующие агрегаты. Выводы в [PRODUCT_RESEARCH.md](PRODUCT_RESEARCH.md), принятые решения в [DECISIONS.md](DECISIONS.md). После каждого результата обновлять состояние и проверять удалённый коммит. Не публиковать базы, экспорты и данные игроков.

## Карта продукта

Подтверждена первая запись 7865dc8 и три blob SHA. Изучены пути desktop/React, знаменатели, соседние запросы и границы D1–D8. См. PRODUCT_RESEARCH. Среда Python 3.12, npm ci, requirements-dev и нативная equity.so подготовлены. Далее — сохранить метод сравнения, связать сессии со списком решений и обеспечить совпадение фильтров полного разбора Final.

Гипотезы и выбор методов сохранены. Сборка исходного HTML прошла, установлен PySide6 6.12.1. Начать с src/Sessions.tsx и ProfileHands, затем D5 и сравнение внутри explore.

## Сессии

Из частоты открывается OpportunityHands сессии с тремя исходами и переходом в штатный реплеер. 3 теста tests/test_sessions.py и npm run typecheck прошли. Проверить путь в Qt после сборки. Далее D5 и сравнение турниров.

## Полный разбор Final

Исправлен D5, пять разных заданий в тесте вместо одного. 6 проверок tests/test_completion_review.py и tests/test_night_review.py прошли. Прежние задания на диске скрыты. Далее — модуль сопоставления в explorer, проверка на синтетической смене состава и переход к исходным решениям.

## Вычисление сравнений

decision_trends.py + explorer.explore. Запрос {stage, ...filters, decision_windows:100} возвращает группы [раньше, недавно], строки с counts, contexts, adjusted и причинами пропусков. Страница {stage, ...filters, page:true, stat, study_group:{ids,cell?}} ограничена теми же датированными возможностями. Синтетический прогон build_alpha25 обеих стадий прошёл. Далее — граничные тесты, проверка веса и удаления турнира, затем интеграция в StageOverview и реплеер.

6 проверок tests/test_decision_trends.py прошли. Синтетика и независимый SQL в REGRESSION.md. Для Qt использовать tests.test_decision_trends.composition_fixture и временный LOCALAPPDATA. Далее — сделать видимыми результат и переходы из обзора.

## Сравнение в интерфейсе

StageOverview → DecisionTrends. Видны обе частоты и сравнение при общей структуре. Доступны позиционные группы, обе истории и переход по глобальным условиям в Decision Review для Final. При research расчёт по запросу. npm run typecheck и npm run build прошли. Следом — Qt-проверки, практика в реплеере и замер на большом архиве.
