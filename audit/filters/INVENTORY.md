# Реестр фильтров: независимая исходная инвентаризация №3

База: UIUX.2, c8a84b72. Это **реестр поверхностей для проверки, не заявление о прохождении**. Пользовательские входы сверены с src/FilterBar.tsx, ResearchFilters.tsx, LineBuilder.tsx, Explorer.tsx, PlayerProfile.tsx, StatisticsPopup.tsx и StackWorkspace.tsx. Машинная проверка приводит expected ID только на синтетике; на частных наборах публикуются лишь агрегаты.

|Область|Единица/условия, которые проверяем|Путь продукта|
|---|---|---|
|Общие ограничения|Rush/Final; даты [от,до), лимит buy-in, уровень, размер BB в фишках [от,до], Hero-позиция, эффективная глубина [от,до), реальное число игроков; позиции выбранных строк (OR), профильная глубина [0,10), [10,20), [20,40), [40,+∞)|explorer.scope / chosen|
|Турнир, сессия|явное членство турнира, полуоткрытое окно даты, игнорирование посторонних параметров при переходе в сессию; индивидуальная раздача и пакет|explorer.explore / sessions_analytics|
|Общие исследовательские условия|169 стартовых рук (OR); pre_event: limp, open, call_open, threebet, fourbet, squeeze, fold_threebet, push, call_push, open_push, cold_call, rejam, call_direct_push, fold_fourbet; table_players=2…9; HU-позиция оппонента; pot=unraised/single/threebet/fourbet/reraised|research_filters.match|
|Постфлоп|увиденная улица против фактически принятого решения; flop/turn/river × check/bet/call/raise/fold; cbet, fold_cbet, check_raise, missed_cbet, delayed_cbet, turn_probe; ip/oop и позиция оппонента в контексте одного решения, а не разных событий|research_filters, line_filters, postflop_context|
|Результаты|net>0/<0/=0; showdown/non_showdown/unknown; min/max результата, EV, net−EV (фишки), покрытие EV|research_filters.match; explorer.hand_filters; popup_stats.result_case|
|История|точные карты, поиск ID/карт/позиции, улица решения + действие, pot_type, полный стек после возврата, позиции, outcome; hits/opportunities/missed; сортировки played/net/ev/effective/position в обе стороны, единицы, равные ключи id, границы страниц|explorer.page; replay_summaries|
|Дерево AND/OR/NOT|трёхзначная логика, неизвестное не обращается в истину; позиция, конкретная карта и класс; стартовый стек, число игроков, результат; роли Hero/оппонента; кол-во префлоп-рейзов и участников на улице; seen/acted/end/exit/ip/oop/middle/split/allin/limped; adjusted/missing; showdown|line_filters.compile_tree, evaluate, decisions|
|Роли и линии|any, first, open, limp, call, 3bet, 4bet, last, push, reply, aggressor; exact/fragment/ordered/hero/villain; привязка всех шагов к выбранному оппоненту; BB/chips/% pot (до действия)/toBB/toChips; границы включительны|line_filters.decode, line_matches|
|Попапы и матрицы|opener vs действующий aggressor vs direct pusher; direct/sizing/blind/position/seats/depth/push_depth; result/pot/relative/holding; ветви cbet_filter; клетка 169 → hits/opps/missed → список, инспектор и реплеер|popup_stats, night_stats, cbet_stats, src/*Popup*, StatDetail|
|Стековая матрица|Hero starting stack vs min начальных стеков Hero/один оппонент заданной роли; [a,b); unknown/ambiguous/роль не найдена; объединение выбранных ячеек и пересечение с глобальным контекстом|stack_analytics.filter_scope/report|
|Leak/графики|leak_window, leak_direct_sample; окна 25/50% и 1k/5k/10k, недавние/позиции/сравнения; единица выборки руки vs возможности|explorer.explore, leak_tracker, Graphs|

Для проверки прямого пользовательского пути результатом считается множество ID, а для упорядоченных страниц — точный порядок ID. Проценты и совпадение количества отдельно доказательством не являются. Рабочие ограничения (что реально не проверено) будут сохранены с результатами. Пользовательские UI-переходы проверяет также направление №4; семантику первичного ledger — №1/2.
