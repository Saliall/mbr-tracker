# Подключение

Распакуйте ZIP **вне** чистого checkout `integration/prototype`. Сверьте `git rev-parse HEAD` с BASE_COMMIT.txt, затем из корня:

```sh
git apply --check /path/decision_state_engine.patch
git apply /path/decision_state_engine.patch
python -m pytest tests/test_decision_state.py --benchmark-disable
```

Отдельные копии файлов в ZIP даны для просмотра; не копируйте их поверх патча. Python 3.12, для тестов — requirements-dev.txt и сборка equity по README. Runtime модуля — стандартная библиотека + существующие core и final_facts. Патч только добавляет файлы, не меняет импорт, схему, менеджер БД, статистику, политику EV или сборку EXE. Обратное применение `git apply -R /path/decision_state_engine.patch` на неизменённых файлах.

## Чтение архива v4

```python
from decision_state import batch, dumps

def export_final(conn, stream, on_error):
    # Уже открытая локальная копия; предпочтительно SQLite mode=ro.
    rows = conn.execute("SELECT raw FROM hands WHERE stage='final'")
    for item in batch(row[0] for row in rows):
        if item['error'] is not None:
            on_error(item['row'], item['error'])
            continue
        for state in item['states']:
            stream.write(dumps(state) + '\n')
```

Не делать fetchall, list(batch(...)) и не хранить все снимки в одном отчёте. При импорте из разных архивов проверку ID/digest оставить существующему store. Внешний реплеер выбирает `decision(raw,i)` и читает только `players`, `actions`, `street`, `board`, `hole`, `layers`, `unmatched`; исход показывается отдельно. Диапазонной модели передавать `range_model(state=s, opponent=name)` без raw, итогов, следующих снимков или записей из будущих раздач.

## Контракт с будущим математическим патчем

Ниже исполнимая подготовка **гипотезы**, а не чтение реального продолжения. На синтетическом Final все по 100, анте 4; CO уже сбросил, Hero моделирует повышение до 96, SB и BB фолдят, UTG уравнивает. Один возможный исход — весь банк 242 достаётся Hero. Другой — UTG. Стек CO в обоих случаях 96.

```python
from decision_state import decision, settle
from tests.fixtures import allin
s = decision(allin().replace('5-max', '9-max'), 0)
paid = dict(Hero=100, UTG=100, CO=4, SB=14, BB=24)
a = settle(s, paid, [{'Hero':242}], folded=['SB','BB'])
b = settle(s, paid, [{'UTG':242}], folded=['SB','BB'])
assert a['stacks'] == dict(Hero=242,SB=86,BB=76,UTG=0,CO=96)
assert a['busts']['UTG']['recipients'] == ['Hero']
assert b['busts']['Hero']['recipients'] == ['UTG']
```

Пример адаптера. `icm_after_hand` и `mystery_after_hand` — передаваемые вызывающим кодом функции-обёртки, **не** утверждение о сигнатурах ещё не интегрированного ядра. `terms` берётся только из проверенного источника правил, известных до решения. Не передавать фактическую сумму выпавшего приза.

```python
def evaluate_branch(s, outcome, terms, icm_after_hand, mystery_after_hand):
    if s['field_size'] != len(s['players']):
        return {'status':'unknown_field'}
    if terms.get('payouts') is None or terms.get('bounty') is None:
        return {'status':'unknown_terms'}
    starts = {n:p['start'] for n,p in s['players'].items()}
    survivors = {n:v for n,v in outcome['stacks'].items() if v > 0}
    common = dict(hero='Hero', initial=starts, remaining=survivors,
                  eliminated=outcome['busts'], field_before=s['field_size'])
    return dict(status='ok',
        placement=icm_after_hand(**common, payouts=terms['payouts']),
        mystery=mystery_after_hand(**common, rules=terms['bounty'],
            layers=outcome['layers'], awards=outcome['awards'],
            covers=s['covers'], returns=outcome['unmatched']))
```

Для `evaluate_branch(s,a,terms,icm_adapter,bounty_adapter)` ICM-обёртка получает четыре положительных стека и отдельно выбывшего UTG. Для `b` она должна обработать уже занятое Hero место, а не посылать нулевой стек в ICM живых игроков. При нескольких KO передавайте весь busts одной группой: сортировка и равенство стартовых стеков, распределение bounty при делёжке, уже гарантированные выплаты — ответственность проверенных правил и внешнего ядра. Не считать остатки за спиной при неразыгранном банке распределением для ICM. Вероятности ветвей и альтернативный денежный EV здесь не вычисляются.
