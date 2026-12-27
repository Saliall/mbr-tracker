# Фактические матрицы и эталон

**Проверен интеграционный код** `5d2412208500f353ebb3ce66b6aefc6c3f2af701`. В конфликте `StrategyComparison.tsx` значение, числитель и знаменатель получаются одним вызовом `displayCell`, а `MatrixFill` отвечает только за визуализацию. Контекстные ограничения и перепроверка старых привязок сохранены. Дополнительных изменений продукта не потребовалось.

Проверено в Qt WebEngine 6.12.1, Linux offscreen, русский интерфейс 1366×768, изолированная база. Из пяти возможностей BTN RFI: AKs без эталона — 1/3 и фактическая ширина полосы 1/3; из соответствующих полному эталону — 0/2 и полоса нулевой длины, эталон 75%, разница −75 п. п. У 44 открытие без подходящего эталона: сырая ячейка 100%, при сравнении — прочерк без заливки, а не 100%. У QJs нет наблюдений: ∅, полный эталон по четырём мастям 25%. Из такой ячейки тренажёр открылся с ограничением QJs, возврат сохранил руку и режим разницы; прямой вход из статистики после привязки открыл ту же стратегию без ограничения руки. Противоречащий RFI контекст нельзя подтвердить или использовать для прямого входа, в том числе через старую сохранённую привязку.

**Регрессия для объединённого интерфейса:** [review_matrix_qt.py](../../tools/review_matrix_qt.py) дополнительно измеряет относительную ширину отрисованных полос и проходит оба входа в тренажёр. Воспроизведение после сборки UI и native equity:

```sh
node --experimental-strip-types --test tests/ui/{comparison,situation-context,unified-matrix-review,profile-interaction}.test.mjs
python -m pytest --benchmark-disable -q tests/test_unified_matrix_review.py tests/test_night_stats.py tests/test_training_store.py
QT_QPA_PLATFORM=offscreen QTWEBENGINE_DISABLE_SANDBOX=1 QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu python tools/review_strategy_context_qt.py
QT_QPA_PLATFORM=offscreen QTWEBENGINE_DISABLE_SANDBOX=1 QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu python tools/review_matrix_qt.py
```

Результат: 21 Node, 5 Python, оба нативных сценария прошли. Тесты сверяют физические комбинации и знаменатели, а проверка интерфейса использует синтетический BTN RFI; это не новая проверка всех определений покерной статистики и не испытание пользовательской базы.
