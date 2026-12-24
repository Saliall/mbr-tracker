# Проверка рабочих экранов MBR Tracker

Запускайте из корня проекта после сборки `dist/index.html`, установки зависимостей Python/PySide6 и сборки штатного нативного модуля equity для своей ОС. Это десктопное приложение на Qt WebEngine, а не предпросмотр в браузере.

## Воспроизводимая учебная база

Команды ниже предназначены для PowerShell в чистом каталоге. Временная база изолирована от архива игрока: входной файл создаётся из публичных тестовых примеров, а все значения интерфейса вычисляет обычный импортёр.

```powershell
$env:LOCALAPPDATA = Join-Path ([System.IO.Path]::GetTempPath()) ("mbr-workbench-" + [guid]::NewGuid())
New-Item -ItemType Directory -Force $env:LOCALAPPDATA | Out-Null
$env:MBR_FIXTURE = Join-Path $env:LOCALAPPDATA 'sample.zip'
$env:QT_SCALE_FACTOR = '1'
python tools/uiux_workstation_sample.py $env:MBR_FIXTURE
if ($LASTEXITCODE) { exit $LASTEXITCODE }
python -c "import os,store,database_manager; c=store.connect(); n,e=store.import_paths(c,[os.environ['MBR_FIXTURE']],batch_size=200); c.close(); assert not e and n['rush']==640 and n['final']==320,(n,e); database_manager.command(dict(action='rename',key=1,name='Учебный архив'))"
if ($LASTEXITCODE) { exit $LASTEXITCODE }
python tools/uiux_workstation_gate.py --output screenshots/1366 --width 1366 --height 768 --extended
if ($LASTEXITCODE) { exit $LASTEXITCODE }
python tools/uiux_workstation_gate.py --output screenshots/1920 --width 1920 --height 1080 --extended
if ($LASTEXITCODE) { exit $LASTEXITCODE }
```

В Linux без дисплея подходят `QT_QPA_PLATFORM=offscreen`, `QT_QUICK_BACKEND=software`, `QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu`. Для сравнения с прежней сборкой передайте `--source /path/to/old-checkout`; у неё также должен быть собран свой `dist/index.html`. На старой версии пропустите `--extended` (ранняя панель фильтров организована иначе).

## Что подтверждает проверка

- Реальная навигация мышью через все 12 разделов, 15 захватов десктопного представления после загрузки. Проверяется отсутствие горизонтального переполнения документа и ошибок интерфейса. Широким таблицам разрешена собственная прокрутка.
- Статистика RFI по BTN, 169 классов, три режима выборки по конкретному классу. Числитель/знаменатель и порядок ID сопоставляются с отдельным запросом SQLite к архиву.
- Раздача из матрицы открывается в реплеере, шаг меняется, после возврата сохраняется класс и та же исходная строка. Менеджер баз открывается и закрывается.
- `--extended`: выбор позиции с клавиатуры, применение, проверка страниц Rush и Final по ID; скрытие неприменимых фильтров в кросс-стадийных и независимых разделах, сохранение рабочего контекста и сброс. Из Final-раздачи открывается **конкретный** момент в ретроспективном анализе; возврат восстанавливает раздачу, улицу и кадр реплеера.
- Скрипт не заменяет проверку упакованного EXE, визуальное ревью, тестирование импорта из нативного диалога или отдельный аудит математики. Для публичных снимков используйте только учебную базу; личные архивы и их снимки не публикуются.
