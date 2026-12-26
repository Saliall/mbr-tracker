import type {Page} from "./WorkspaceShell";
import type {CBetMode} from "./popupConfig";
import {lookup} from "./statSearch.ts";

// Each destination uses the existing report with its own scope. The three
// continuation views expose all size bands, streets and response columns.
export type Destination=Page|"finance"|"cross";
export type ReportLink=Destination|CBetMode|"matrix"|"places";
type Link=[ReportLink,string,string,string];
const reactions="postflop flop turn river cbet call raise fold IP OOP sizing сайзинг размер ставки реакция ответ";
const links:Link[]=[
 ["matrix","Матрица стартовых рук","Starting hand matrix","range hands hole cards комбинации диапазон рук стартеры 169"],
 ["hero","Сайзинг C-Bet и ответы соперников","C-Bet sizing and opponent responses",reactions+" hero share of bets доля ставок частота frequency distribution"],
 ["vs","Ответы на C-Bet соперника","Facing a C-Bet",reactions+" vs opponent защита"],
 ["missed","После пропуска C-Bet без позиции","After a missed C-Bet OOP",reactions+" missed skip пропущенный пропуск"],
 ["Positions","Результаты по позициям","Results by position","позиции позиция BTN SB BB CO UTG HJ MP winrate EV BB/100 винрейт"],
 ["cross","Позиции × стеки","Positions × stacks","stack depth эффективный стек глубина bb/100 winrate позиции по стекам"],
 ["Graphs","Графики выигрыша и EV","Results and EV graphs","net chips showdown non showdown red line blue line красная синяя линия график фишки профит all in ev bb/100 winrate винрейт"],
 ["finance","Прибыль и ROI по бай-инам","Profit and ROI by buy-in","roi money profit cash payout financial cost финансы прибыль выплаты расходы байин деньги"],
 ["Rush → Final","Выход в Final и перенос фишек","Final rate and entry stacks","rush final carry starting stack transfer rank chips финалка проход выходы пронос стек ранги медиана стартовый средний"],
 ["places","Итоговые места в Final","Final placements","top 3 top3 топ 3 топ3 wins place первое финалка победы распределение среднее место места"],
 ["Hands","Архив раздач и реплеер","Hand history and replayer","hands history replay hand id hh раздача раздачи история повтор просмотр реплей"],
 ["Tournaments","Архив турниров","Tournament archive","tournaments турнир id история турниры"],
 ["Sessions","Итоги сессии","Session results","сессии сессия session час длительность volume"],
 ["Compare & practice","Сравнение и практика","Compare & practice","динамика сравнить повторить тренировка разбор decisions trends"],
 ["Leak Tracker","Leak Tracker · цели","Leak Tracker · goals","цель лик лики утечки отклонения"],
 ["Decision Review","Разбор архива Final","Final decision review","call push all in колл ревью полный разбор"],
 ["Decision Analysis","Анализ решения Final","Final decision analysis","equity эквити ICM bounty баунти диапазоны ranges model модель"],
];
export const reportsFor=(search:string)=>links.filter(([,ru,en,tags])=>lookup(search,"",ru,en,tags));
