# Ограничения

* Только архивный PokerCraft Mystery Battle Royale NLHE с грамматикой заголовка проекта и одной доской. Нет straddle, нескольких бордов, трат времени, отменённых рук, сторонних конвертеров или режима live. Текст должен содержать SUMMARY и Total pot. Поддерживаются обычные ante, small/big blind, целые фишки и разделители тысяч как в core. Частичные слоты карт: `??`, `?`, `XX`; нераспознанный формат может отклоняться. Карты оппонентов не экспортируются даже при раннем показе. `actual()` имеет более строгую грамматику core и может не принять плейсхолдеры.
* Снимок строится из префикса. `decision` проверяет наличие завершающей секции, а не достоверность суффикса; `decisions` дополнительно проверяет закрытие торговли, runout и общий баланс, поэтому повреждённая концовка может отклонить **руку**, но не изменить предыдущий снимок. Это не проверка подлинности: нельзя выявить все пропуски мест, ходов и ошибочные выплаты, сохранившие баланс. Истории с пропущенными обязательными постами обычно отклоняются, на Final допускается отсутствующий SB. В Rush не проверяется строгая очерёдность fast fold, восстанавливается только записанный порядок; незаписанное время фактического клика неизвестно.
* Final определяется только 9-max по соглашению core. Число участников на Final предполагает полную исходную рассадку единственного финального стола. При подозрении на неполный экспорт не использовать для ICM. Участников других столов восстановить нельзя. Бай-ин не задаёт комиссию, выплаты или закон баунти. Таблиц выплат по умолчанию нет.
* Модель легальности следует соглашениям проекта: повышение до price + последнего полного шага, неполное только при исчерпании; накопленное повышение сравнивается с ценой последнего действия. При бесплатном check не предлагается fold. Номинальный колл короткого BB с последующим возвратом распознаётся, в состоянии показывается фактическая цена при отсутствии других отвечающих. Особенно редкие клиентские исключения, dead blinds, неполные посты и принудительные фолды с нулевым стеком требуют дополнительной сверки с экспортами; такие фолды не создают решения, а терминальная модель не принимает folded all-in.
* `scenario` и `settle` — расчёт фишек для заданных вкладов без рейка, не валидатор всей гипотетической последовательности ставок. Не проверяют достижимость комбинаций наград единой раскладкой карт, порядок odd chips, ранги рук, гарантированные места, право на конкретный приз или вероятности. Вызывающая сторона отвечает за непротиворечивые исходы. Победители последнего слоя — только данные для правил баунти. Нет ICM, Mystery EV, солвера, HUD, UI или изменений существующей оценки EV.
* Снимки — изменяемые независимые словари. Не передавайте модифицированные данные обратно как оригинальные. Память ограничена одной рукой при потоковом потреблении; копирование истории для каждого решения может быть квадратичным по длине одной экстремально длинной раздачи. Не проверялись приватные архивы, Windows EXE и ещё не интегрированный математический патч.

## Alpha.1 Decision Workbench

- Архивный Final, только fold/call против единственного другого живого
  игрока, уже в all-in. При незакрытой торговле, неясном приоритете нечётных
  фишек или отсутствующем составе поля расчёт отклоняется. Общий UI-расчёт
  equity для заданного диапазона доступен heads-up; многоместный механизм
  исключает пересечения карт, но не оценивает денежные стратегии.
- Правила GG EU привязаны к опубликованному снимку. Для PokerOK нужен
  пользовательский профиль с полным дискретным распределением; ни дата
  архива, ни один бай-ин не подтверждают применимость. Округление долей до
  цента и комиссии с отдельных банков не моделируются; пользователь явно
  подтверждает применяемый сценарий. Будущая пропорциональная оценка
  отключена по умолчанию и не включена в основной денежный EV.
- Review проверяет до 100 рук/20 моделей на страницу, не строит
  opponent ranges из шоудауна и кэширует результаты только в активном
  сеансе. Оценки не являются диагнозом ошибок. Неподтверждённые или
  недоступные сценарии не получают выдуманного EV.
- Details показывает только Hero с явно записанными Dealt-картами.
  Отсутствие выборки и нулевая частота различаются. Поздние cbet,
  steal/resteal, fold-to-4bet не подменены более широкими суррогатами.
- Профилирование синтетическое; реальные архивы и ручной Windows GUI в
  этой сессии не проверялись. См. MANUAL_TEST_PLAN и BENCHMARK_RESULTS.

## Engineering hardening
- Partial monetary EV includes prize ICM and expected immediate bounty only.
  Its confidence interval estimates deal-sampling uncertainty in the chosen
  model, not opponent range, rule validity, prize draw risk, or model error.
- Explicit job cancellation is for reads only. Database writes, restore and
  migration complete on transactional boundaries; busy non-cancellable work
  can still delay shutdown. No concurrent-write performance claims.

Completion adds local rotating diagnostics (at most four 256 KiB log
files and at most 256 records per explicit JSON export). Only controlled
command categories, request IDs, coarse errors and timings are sent to
disk, never histories, aliases, ranges or file paths. The export only
includes events from the past seven days; stale log files are removed
on startup, so file aging is best-effort while the application stays open.
No uploads, no automatic reporting, and write failures do not abort play history work.

## Completion: resumable Decision Review
The optional bulk path reads a consistent snapshot of the active archive and
writes completed batches to a separate local SQLite results store. Active
archive ID and a content fingerprint isolate overlapping BR IDs; settings
and model version are part of job identity. A physical archive stamp guards
result paging: normal checkpoint/mtime changes may conservatively require
resume/verification even if the logical revision stayed the same. A long
review can hold an archive read snapshot and delay WAL truncation until it
pauses or closes; writes are not silently interrupted. The separate derived
database is not a user history backup and currently has no automatic job
purge. Unscored candidates remain unscored. Partial EV and the deal-sampling
interval do not account for risk from the model, uncertain rules or ranges.
