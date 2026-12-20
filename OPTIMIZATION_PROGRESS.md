# alpha.11 — cold queries
База и откат: [PR #15](https://github.com/Saliall/mbr-tracker/pull/15), [de6395c798a8ca35242788dc37993c789c900cf7](https://github.com/Saliall/mbr-tracker/tree/de6395c798a8ca35242788dc37993c789c900cf7), не main. Ветка perf/alpha-11-cold-queries. GitHub без авторизации: push заблокирован, коммиты локальные.

ALPHA10_PERFORMANCE.md: уже материализованы выборки графика, профиля и разрез мест; есть индекс Hero и хронологии, точный total отдельный, кэш потока с data_version. Не повторять эксперименты с импортом. Из задания на 500k (с, не локальный baseline): матрица 6.24, профиль 4.75, график 4.76, попап 1.87, список 0.83.

Далее: mixed 100k, сравнить прямые вызовы без кэша на одном файле; перспективные изменения на 500k. Проверить регрессии и Windows отдельно.

## Метод
`python -m pip install -r requirements-dev.txt`; `g++ -O3 -std=c++17 -shared -fPIC equity.cpp -o equity.so`; `python -m tools.cold_queries /tmp/mixed.sqlite3 --generate 100000` (для 500000 новый путь). Повтор: та же команда без --generate и числа. Для исходника перенести только скрипт tools/cold_queries.py в дерево de6395c. Сравнивать SHA-256 полных JSON с отсортированными ключами и планы. Файл mixed, индексы alpha.10 до замера; один процесс, новое соединение, прямой backend без ArchiveCache, ОС не сбрасывается. Не старт Qt/EXE, не измерение физически холодного диска. Матрица Final WTSD и дополнительно Rush @sample, профиль Final, сложный Rush AA + single + flop bets с breakdown, Rush seats, первая страница Rush.
До изменения SQL: tests/test_alpha11_cold.py — 1 passed (AA → KK → AA, индексация, импорт, повторная проверка). Запуск PYTHONPATH=/tmp/dev python -m pytest --benchmark-disable -q tests/test_alpha11_cold.py.

## Профиль 100k (Python 3.11.2 SQLite 3.40.1 Linux)
Индексы 0.852 с. Исходные вызовы WTSD/sample/profile/graph/popup/page: 0.3869/0.2304/1.1304/1.4163/0.4408/0.0561 с. План WTSD stats_filter(name) перебирает всю статистику Hero; SQL без агрегации Python 0.347, stage-first 0.426 (отклонить), scan hands 0.198, scan+perf_hero_ledger 0.143. @sample SQL 0.181→0.110. Для второй части profile 0.936→0.702 с ledger; scan дополнительно бесполезен. Равенство строк проверено. Не навязывать scan при селективных фильтрах. Точный total страницы уже использует пару покрывающих индексов.
Попап SQL 0.484→0.323 с с существующим индексом; + scan 0.259, но scan не нужен для покрываемой выборки. График: при фоновом импорте исходные 1.442, FILTER 1.387, CASE 1.477, один json.loads и линейный проход 0.810 с (37 501 идентичных строк). Не вводить постоянные агрегаты. Расширение копии mixed: удалить два необязательных индекса в тестовой копии scale.sqlite3, tools.completion_scale.grow(folder,'mixed',500000,700), performance_indexes.ensure и wal_checkpoint(TRUNCATE).

## Матрица
Использовать существующий ledger только после проверки определения в текущей базе. Для полных матриц стадии (без иных условий) последовательное чтение raw, для фильтров не принуждать полный проход. Без ledger старый план. Не брать p.cards вместо исходного текста: карты могут быть показаны только на вскрытии. Убрано создание словаря на каждую руку. 100k WTSD 0.2192, sample 0.1683 с, оба SHA-256 совпали, 6 passed (test_alpha11_cold, test_night_detail, test_research_filters).

## Профиль и попап
Параллельно с генератором, вторая часть profile: ledger SQL 0.874, материализация 0.805, экспериментальный Python aggregate 0.664 с. Оставить SQLite SUM: материализация для простых фильтров мало даёт, альтернативный агрегатор усложняет NULL, типы и переполнение. В профиле (включая сложный) и frequencies использовать прежний ledger; не менять порядок суммирования денежных величин.
100k при импорте в фоновом режиме: профиль 0.9720, попап 0.3481 с, оба SHA-256 совпали. 20 passed: tests/test_player_profile.py tests/test_alpha10_performance.py tests/*popup*.py.

## Сложный график
Только graph_only + pots + обычное post_action: SQLite вызывает один json.loads и линейный обход. Если массив неканонический, COALESCE оставляет исходный JSON1. Нет изменения правил банка или улицы, порядка графика и выбранных рук. На 100k 0.9007 с при фоновом импорте, исходный SHA-256. 16 passed (test_alpha11_cold, test_research_filters, test_*graph*), в том числе 40 сравнений с обычным путём по Rush/Final. Осталось: полная регрессия, парные замеры и Windows.

## Регрессия и защита
`python -m pytest --benchmark-disable -q`: 309 passed in 29.59s на 7bea50d. При открытом курсоре повторный create_function даёт sqlite3.OperationalError: оставлен исходный SQL при невозможности регистрации. `tests/test_alpha11_cold.py`: 3 passed после исправления. Оба ruff check (включая --select E9,F tests tools) прошли. Шесть SHA-256 100k совпали, итог при фоновом импорте 0.1932/0.1441/0.9415/0.9333/0.3628/0.0619 с. Скрипт дополнен 21 попаданием ArchiveCache с контролем равенства и запретом пересчёта; это отдельно от прямых вызовов. Для PR база dot/alpha10 на de6395c, не main. Windows alpha workflow по pull_request; не запускался.

## Метаданные alpha.11
Только константы desktop.py, src/data.ts и npm version --no-git-tag-version. Без изменения UI и updater. Linux `npm ci && npx tsc --noEmit && npm run build` прошли; `python -m unittest -q test_adapter` 6 OK. 500k: генератор достиг 300k, продолжает. Оставшиеся действия: из /tmp/alpha10 и рабочего дерева выполнить `python -m tools.cold_queries /tmp/scale/scale.sqlite3` после окончания индексации, сопоставить хэши, отчёт и архив. Push без авторизации по-прежнему невозможен.
Расширен тест режимов индекса: 64 отчёта, в том числе новые holding/min_bb/chosen по обеим стадиям, совпали без индекса, с исходным ledger и с посторонним индексом того же имени. `python -m pytest --benchmark-disable -q tests/test_alpha11_cold.py`: 4 passed. Выборка 500k ещё генерируется. Не запускать A/B до завершения ensure.

## 500k, первая пара A → B
250k Final / 250k Rush. Индексы отдельно 30.844 с. Одинаковый файл, после индексации сначала de6395c, затем 9bc7dee. WTSD 9.8294→1.4144, sample 1.3262→0.7549, profile 6.6399→5.2521, graph 9.9318→4.3967, popup 3.1788→1.7916, page 0.3308→0.3576 с. 6/6 SHA-256 совпали. Не считать 6.95× устойчивым ускорением: 3.2 GiB при 4 GiB RAM, преимущество второй версии от кэша ОС возможно. Необходим контроль B → A без повторного импорта. В первом проходе 21/21 cache hits для каждого из 6 вызовов каждой версии (медианы <0.6 мс).
