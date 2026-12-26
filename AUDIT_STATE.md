# MBR Tracker · независимая проверка 26.12.2026

Ветка `audit/astra-independent-review`. Исходный HEAD [dot/commercial-audit-3](https://github.com/Saliall/mbr-tracker/commit/54bbbdf3c1b26599f955973d20feaa9e3fe7e497), **54bbbdf3c1b26599f955973d20feaa9e3fe7e497**. Версия 0.3.0-beta.1-audit.3, тег `mbr-ui-v0.3.0-beta.1-audit.3` → `3f48daffbcdcbb48a88e14d84fe805fa5ddb7e47`. После тега изменены только AUDIT3_PROGRESS.md и audit3/coordinator/REPORT_SUMMARY.md. Найдены audit/, audit2/, audit3/ и шесть индивидуальных отчётов III. Код продукта не меняем.

## Ход
- База проверена, удалённая запись подтверждена коммитом de9a723 и чтением файлов.
- Порог повторного рейза в Rush и Final подтверждён [preflop.py](independent/preflop.py).
- D1. Одно пропущенное действие меняет префлоп-статы и EV [gap.py](independent/gap.py).
- D2. Расхождение в позициях Rush и Steal при пустом баттоне [button.py](independent/button.py).
- D3. Два банка с 42 возможными риверами. EV подтверждена, на полностью рассчитанных банках возможна тихая подмена получателя [layers.py](independent/layers.py).
- D4. Фактический вылет допускает первое место в архиве и сессиях [places.py](independent/places.py).
- D5. Приоритетный дефект на валидных данных. Полный Decision Review теряет фильтры BB и research и повторно выдаёт одну задачу [bulk.py](independent/bulk.py).
- D6. ROI на согласованных данных верен. Нулевой и дробно-центовый конфликт теряется при объединении сводок [cash.py](independent/cash.py).
- D7. При падающем BB два пути классификации выдают Rush и добавляют знаменатели [stage.py](independent/stage.py).
- Контроль. Сошлись мультивей-контбеты, Leak Tracker, матрица, график, BB/100 и фильтры покрытия [streets.py](independent/streets.py).
- Перепроверены на контрпримерах эталоны III [oracles.py](independent/oracles.py). Два денежных расчёта масштабируют десятичную запятую ×100. Проверяющий QA выявляет D1 и D3, вторичный эталон статов их повторяет.
- D8. Cold call требует лишнего условия относительно формального права рейза. В обеих стадиях пропадает колл перед фактически признанным Squeeze. Эталон III даёт тот же результат [cold.py](independent/cold.py).
- Точечная сверка D1–D8 с материалами I–III завершена. Границы новизны и альтернативные трактовки в FINDINGS.md.
- Final Decision Review. Взвешенные блокеры, equity, ICM, баунти и независимость от последующего вскрытия сошлись [model.py](independent/model.py).

## Возобновление
Содержательная проверка окончена. Осталась проверка финального состава удалённой ветки.

[Выводы и доказательства](FINDINGS.md) · [Примеры](independent/). Python 3.12, SQLite, Linux. Только синтетика. Технических блокеров нет.
