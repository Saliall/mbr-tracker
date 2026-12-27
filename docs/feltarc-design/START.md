# Feltarc Design · Windows x64

Распакуйте ZIP в отдельную папку, не поверх MBR Tracker. Проверить файл можно в PowerShell командой `Get-FileHash .\FeltarcDesign.exe` и сравнением с .sha256.

- При первом запуске с копией полностью закройте Test.4 и запустите **Copy-Test-Profile.cmd** из распакованной папки. Нужен запас места на копию всех баз. Команда запускает тот же FeltarcDesign.exe с параметром --copy-profile. Дождитесь открытия окна. Все дальнейшие запуски через **FeltarcDesign.exe**.
- Для чистого старта сразу запустите **FeltarcDesign.exe**. Если профиль уже создан, используйте База → Открыть копию. Введите имя, выберите рабочую SQLite-базу либо резервный файл и переключитесь на новую запись. В этом режиме копируется только выбранная база.
- Профиль эксперимента находится в %LOCALAPPDATA%\FeltarcDesign\MBRTracker. Нет автообновления и обратной синхронизации. Полная копия учитывает указатель тестового профиля, каталог с внешними базами, библиотеки стратегий и диапазонов, историю из библиотеки и локальные настройки Chromium. При недоступной базе копирование остановится. Никогда не переносите исходный catalog.sqlite3 вручную, в нём абсолютные пути.
- Этот вариант для проверки. Сохраните резервную копию архива. При ошибке не заменяйте файлы рабочего профиля. После копирования обе версии независимы.

For a fresh workspace run FeltarcDesign.exe. To copy an existing profile close the test app and run Copy-Test-Profile.cmd before the first launch. On subsequent launches use FeltarcDesign.exe. Database → Open a copy can also copy a single database into an existing workspace. No changes are synced back.
