# Предметный аудит: реестр и контрольная точка
Основание: тег интерфейса UIUX.2, c8a84b72e; задание и ветка от f845ea554. Только офлайн, без архивов и идентификаторов пользователей.

## Реестр до основных проверок
Источники реализации (не использованы как эталон ожидаемого результата): core.py, final_facts.py, pro_stats.py, decision_state.py, cbet_stats.py, postflop_context.py, night_stats.py, src/StatInfo.tsx. Определения проекта, зафиксированные раньше: ALPHA17_STAT_AUDIT.md, ALPHA22.md; первая версия STAT_DEFINITIONS.md историческая и местами устарела.

|Семейство и все ключи|Что проверять независимо|Статус этого checkpoint|
|---|---|---|
|VPIP, PFR, PFR legal (Final), Raise (Final), Push|Раздачи с добровольным решением, легальным рейзом и количество самих решений различны; техническое действие не решение|Инвентаризировано|
|RFI, Open push, Limp, Iso, Steal|Первый ход, наличие прежнего лимпа, опция BB, тип рейза и позиция до действия|Инвентаризировано|
|3bet, 4bet, Rejam, Squeeze, Cold call|Число предыдущих повышений, коллы между ними, all-in, право повысить; отдельно собственная конвенция Cold call|Инвентаризировано|
|Call/Fold vs open, Call/Fold vs 3bet, Call/Fold vs 4bet, Fold/Call/3Bet vs Steal|Кому адресовано повышение, прямая защита, право колла и право поднять различны|Инвентаризировано|
|Call push, Call direct push, Fold direct push, Call direct push · Cover/Covered/Equal|Рейзер должен поставить всё добровольно; число живых участников, стартовые стеки, не оценка bounty|Инвентаризировано|
|Flop/Turn/River cbet, Fold vs flop/Turn/River cbet|Цепочка инициативы без перехвата; не путать бет тёрна и «второй баррель»|Инвентаризировано|
|Flop donk, Missed Flop cbet, Delayed Turn cbet, Turn probe|Действие до/после префлоп-агрессора, отсутствие ставок, чек вдогон, число способных действовать|Инвентаризировано|
|Check raise, Flop/Turn/River check-raise; Flop/Turn/River bet/raise/fold facing wager (посуличные последние три: Final)|Первый ответ после чека, размер колла, законность повышения|Инвентаризировано|
|WTSD, WTSD postflop, W$SD, WWSF, AF, aggressive action share|Увиденный флоп, доказанность вскрытия, ненулевая выплата/делёж, наличие добровольного решения, неопределённые знаменатели|Инвентаризировано|
|Динамический CBet: герой / против / после пропущенного, 3 улицы, размер + fold/call/raise|Различать одну возможность, несколько ответов и уникальные руки; доли банка до действия|Инвентаризировано|
|Стадия, число игроков, позиции/инициатива, effective start / behind / против рейзера, legal decisions в инспекторе|Стартовая ёмкость стола не число участников; поддержка коротких блайндов, dead button, side pot, short raise|Инвентаризировано|

## Первичные источники, обращение 24 декабря 2026
- [GGPoker: регламент](https://legal.ggpoker.com/poker-games/mystery-battle-royale/), [FAQ](https://help.ggpoker.com/article/Mystery-Battle-Royale---Frequently-Asked-Questions): 18 участников; Rush в стандартном варианте 5-max, до 10 минут или девяти оставшихся. При >9 после таймера отдельный shootout; финал не обязан иметь ровно 9 живых. За выбивание на последней раздаче Rush возможно отдельное bounty по специальному правилу. Фишечный EV не включает денежное ожидание баунти; из самого покрытия стеком нельзя вывести выплату.
- [Hand2Note: глоссарий](https://hand2note.com/Help/Other/glossary), [пример cold call](https://hand2note.com/Blog/Features/right-spots-for-cold-calling); [PokerTracker: статистический справочник PT3, исторический](https://www.pokertracker.com/guides/PT3/general/statistical-reference-guide), [разъяснение PT4](https://www.pokertracker.com/forums/viewtopic.php?t=44633). Определения Cold call различаются; PT4 исключает внесённый блайнд, MBR использует собственную более узкую по позиции за игроком и потенциально более широкую по SB конвенцию. Это не основание молча заменить её.
- [Holdem Manager 3: описания профилей](https://kb.holdemmanager.com/knowledge-base/article/hud-profiles-new-in-holdem-manager-3): подтверждает употребление VPIP/PFR/WTSD/W$SD, но перечень названий не доказывает тождество знаменателей.
- [Hand2Note: контекст и opportunities](https://hand2note.com/Help/Features/smart-reports): счётчик наблюдений и счётчик возможностей не взаимозаменяемы.

## Зафиксированное воспроизведение POK-01
Цепочка: БД → реплеер → наличие проверенных снимков. Синтетическая финальная раздача (использован прежний конструктор, но **новая** проверка состояния инспектора): Hero ставит анте 20 и SB 50; соперник all-in в анте 3. Сначала возвращены лишние 17 анте, затем записан технический номинальный колл 50 и возврат 100. На спор остаётся ровно 3+3, ни одного решения. Импорт и итог стека верны. При baseline запуске `python -m pytest -q tests/test_audit_poker_prefix.py` результат **FAIL**, реплеер пишет «только запись» вместо подтверждённого отсутствия решений: строгий разбор перепутал возврат анте с live-ставкой. Дефект покрытия, не денежная потеря.

До исправления на закрытой малой БД команда `PYTHONPATH=. python audit/poker/prefix_coverage.py <файл>`: 2320 Rush и 1207 Final приняты строгим разбором. Одна короткая Rush распознана только контекстом турнира в БД, а не заголовком: публичный реплеер применяет стадию из БД, standalone decisions(raw) — только локальные сведения. Персональные результаты не сохранены.

Дополнительные источники: [ICMIZER, специальная поддержка MBR](https://support.icmpoker.com/en/articles/9456797-ggpoker-mystery-bounty-battle-royale-support), [вкладка MBR PokerCraft](https://help.ggpoker.net/article/Mystery-Battle-Royale-tab---Frequently-Asked-Questions), [турнирные правила ставок, TDA](https://www.pokertda.com/view-poker-tda-rules/). Успешная загрузка трекером или модель ICMIZER — не доказательство равенства GTO, доходности решения или всех внутренних частот стороннего продукта.
