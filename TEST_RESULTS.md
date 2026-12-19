# Локальная проверка

База `db0ab43b537b808f76f57515d344eb0c6d71a71f` (`integration/prototype`). Linux x86_64, CPython 3.12.16, зависимости requirements-dev.txt, g++ 12.2.0: `g++ -O3 -std=c++17 -shared -fPIC equity.cpp -o equity.so`. Для базовой линии использована отдельная чистая рабочая копия того же коммита с тем же native-модулем.

| Проверка | База | С модулем |
|---|---:|---:|
| `python -m pytest --benchmark-disable -q` | 94 passed | 126 passed |
| `python -m pytest -q test_adapter.py` отдельно | 6 passed | 6 passed |
| `python -m pytest tests/test_decision_state.py -q` | — | 32 passed (включены в 126) |
| `python -m pytest -q --benchmark-only` | — | 3 passed, 123 skipped по фильтру |
| `python -m ruff check .` | — | passed |
| `python -m ruff check --select E9,F tests tools` | — | passed |

Проверены синтетические префлоп, BB option, HU, улицы, позиции 2–9, короткие блайнды и рейзы, повторное открытие на 59/60, несколько all-in, слои, мёртвые деньги, split и разные кандидаты KO, возвраты, баланс, пропуски, карты, сериализация, ленивость, замена будущих действий/карт/победителя. Для 500 наборов стеков с seed=42 слои all-in дополнительно сопоставлены с подсчётом по одной фишке. Существующие тесты статистики, базы и EV прошли; производственные файлы трекера не изменены. Это не сравнение частных выборок из REGRESSION.md, не разрешение расхождений H2N и не тест CI/Windows.

## Пакетная скорость

Один процесс, `time.perf_counter`, один прогрев и три измерения по 10 000 сгенерированных рук, одно решение в каждой. Число состояний проверялось. Время включает генерацию текста и обработку batch, без диска, SQLite, сериализации и расчёта equity. Результат в раздачах/с:

* 5-max: 3574.2, 3584.2, 3534.0; медиана **3574.2**.
* 9-max: 3326.9, 3245.7, 3289.4; медиана **3289.4**.

```python
from decision_state import batch
from tests.fixtures import allin
from time import perf_counter
for table in ('5-max','9-max'):
    for i in range(4):
        t = perf_counter()
        n = sum(len(x['states']) for x in batch(allin(j).replace('5-max',table) for j in range(10000)))
        elapsed = perf_counter()-t
        assert n == 10000
        print(table, i, round(n/elapsed,1))
```

Один шаблон с меняющимся ID, для Final меняется заголовок, не профиль реальных финальных столов и не обещание скорости импорта. Нет приватных данных и измерения пика RSS.

## Установка патча

В чистой рабочей копии базы выполнены `git apply --check`, `git apply`, Python-блоки примеров DECISION_STATE_API.md и INTEGRATION.md (без вызова отсутствующего математического ядра), оба запуска pytest — 126 и 6 passed. После `git apply -R` рабочее дерево чистое. Заключительная запись об этой проверке меняет только настоящий отчёт.

Windows integration on db0ab43 (Python 3.12): 134 passed including adapter,
premature refund rejection and split ante/blind refunds. Offline ZIP replay
yielded 3,505 Rush, 1,590 Final and one unknown decision without errors.
All hands, players, stats and final_context rows matched the pre-change baseline.
