# alpha.11 — cold queries
База и откат: [PR #15](https://github.com/Saliall/mbr-tracker/pull/15), [de6395c798a8ca35242788dc37993c789c900cf7](https://github.com/Saliall/mbr-tracker/tree/de6395c798a8ca35242788dc37993c789c900cf7), не main. Ветка perf/alpha-11-cold-queries. GitHub без авторизации: push заблокирован, коммиты локальные.

ALPHA10_PERFORMANCE.md: уже материализованы выборки графика, профиля и разрез мест; есть индекс Hero и хронологии, точный total отдельный, кэш потока с data_version. Не повторять эксперименты с импортом. Из задания на 500k (с, не локальный baseline): матрица 6.24, профиль 4.75, график 4.76, попап 1.87, список 0.83.

Далее: mixed 100k, сравнить прямые вызовы без кэша на одном файле; перспективные изменения на 500k. Проверить регрессии и Windows отдельно.

## Метод
`python -m pip install -r requirements-dev.txt`; `g++ -O3 -std=c++17 -shared -fPIC equity.cpp -o equity.so`; `python -m tools.cold_queries /tmp/mixed.sqlite3 --generate 100000` (для 500000 новый путь). Повтор: та же команда без --generate и числа. Для исходника перенести только скрипт tools/cold_queries.py в дерево de6395c. Сравнивать SHA-256 полных JSON с отсортированными ключами и планы. Файл mixed, индексы alpha.10 до замера; один процесс, новое соединение, прямой backend без ArchiveCache, ОС не сбрасывается. Не старт Qt/EXE, не измерение физически холодного диска. Матрица Final WTSD и дополнительно Rush @sample, профиль Final, сложный Rush AA + single + flop bets с breakdown, Rush seats, первая страница Rush.
До изменения SQL: tests/test_alpha11_cold.py — 1 passed (AA → KK → AA, индексация, импорт, повторная проверка). Запуск PYTHONPATH=/tmp/dev python -m pytest --benchmark-disable -q tests/test_alpha11_cold.py.

## Профиль 100k (Python 3.11.2 SQLite 3.40.1 Linux)
Индексы 0.852 с. Исходные вызовы WTSD/sample/profile/graph/popup/page: 0.3869/0.2304/1.1304/1.4163/0.4408/0.0561 с. План WTSD stats_filter(name) перебирает всю статистику Hero; SQL без агрегации Python 0.347, stage-first 0.426 (отклонить), scan hands 0.198, scan+perf_hero_ledger 0.143. @sample SQL 0.181→0.110. Для второй части profile 0.936→0.702 с ledger; scan дополнительно бесполезен. Равенство строк проверено. Не навязывать scan при селективных фильтрах. Точный total страницы уже использует пару покрывающих индексов.
