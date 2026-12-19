import {getLanguage} from "./i18n";
import {useId,useState} from "react";

type StatSpec = {group:"Preflop"|"Flop"|"Turn"|"River"|"Showdown"|"Postflop"; label:string; help:string; en:string};
export const STATS:Record<string,StatSpec>={
  VPIP:{group:"Preflop",label:"VPIP",help:"Как часто игрок добровольно вкладывал фишки до флопа. Коллы и рейзы / раздачи с решением на префлопе. Блайнды без действия не считаются.",en:"Voluntarily called or raised / hands with a recorded preflop decision."},
  PFR:{group:"Preflop",label:"PFR",help:"Как часто игрок рейзил до флопа: раздачи с рейзом / раздачи, где у него было решение.",en:"Raised / hands with a recorded preflop decision."},
  RFI:{group:"Preflop",label:"RFI",help:"Как часто игрок открывал банк рейзом, когда до него никто не вступил добровольно. Учитываются только доступные рейзы.",en:"Raised on first action in an unopened pot / suitable legal raise opportunities."},
  "3bet":{group:"Preflop",label:"3-Bet",help:"Рейз после одного чужого рейза / ситуации, где такой ререйз был возможен.",en:"Raised / legal raising opportunities facing one raise."},
  "4bet":{group:"Preflop",label:"4-Bet",help:"Рейз после 3-бета / ситуации, где такой ререйз был возможен.",en:"Raised / legal raising opportunities facing two raises."},
  "Fold vs 3bet":{group:"Preflop",label:"Fold vs 3-Bet",help:"Фолд после своего открытия в ответ на 3-бет / ситуации, где открывший игрок столкнулся с 3-бетом.",en:"Opener folded / opener faced a 3-bet."},
  "Call vs 3bet":{group:"Preflop",label:"Call vs 3-Bet",help:"Колл 3-бета после своего открытия / ситуации, где открывший игрок столкнулся с 3-бетом.",en:"Opener called / opener faced a 3-bet."},
  Limp:{group:"Preflop",label:"Limp",help:"Колл блайнда без предыдущего рейза / первые действия игрока, когда он должен был доставить фишки.",en:"Called / first action facing chips without a prior raise."},
  Squeeze:{group:"Preflop",label:"Squeeze",help:"Рейз после рейза и колла / ситуации, где такой рейз был возможен.",en:"Raised / legal raises after one raise and callers."},
  Iso:{group:"Preflop",label:"Iso",help:"Рейз после лимпов / доступные рейзы без предыдущего рейза.",en:"Raised after limps / legal raises with no previous raise."},
  Push:{group:"Preflop",label:"Push",help:"Олл-ин рейзом / ситуации, где разрешалось рейзить.",en:"Raised all-in / legal preflop raises."},
  "Flop cbet":{group:"Flop",label:"Flop C-Bet",help:"Ставка на флопе от игрока, который последним рейзил префлоп / его возможности поставить на флопе без ставки.",en:"Continuation bet / suitable opportunities as preflop aggressor on an unbet flop."},
  "Fold vs flop cbet":{group:"Flop",label:"Fold vs Flop C-Bet",help:"Фолд в ответ на контбет флопа / случаи, когда игрок напрямую столкнулся с этим контбетом.",en:"Folded / faced the flop continuation bet directly."},
  "Flop donk":{group:"Flop",label:"Flop donk",help:"Ставка до хода префлоп-агрессора / доступные ситуации для такой ставки.",en:"Led / legal lead before the active preflop aggressor acted."},
  "Check raise":{group:"Postflop",label:"Check-raise",help:"Рейз после собственного чека / ситуации, где после чека игрок столкнулся со ставкой и мог рейзить.",en:"Raised / legal raises facing a wager after checking."},
  WTSD:{group:"Showdown",label:"WTSD",help:"Дошёл до шоудауна / увидел флоп. Не измеряет, как часто игрок выигрывает на вскрытии.",en:"Reached showdown / saw the flop."},
  "WTSD postflop":{group:"Showdown",label:"WTSD postflop",help:"Дошёл до шоудауна / увидел флоп и хотя бы раз принимал решение после флопа.",en:"Reached showdown / saw the flop and had a postflop decision."},
  "W$SD":{group:"Showdown",label:"W$SD",help:"Получил фишки на шоудауне / дошёл до шоудауна после флопа. При дележе получение части банка тоже считается.",en:"Collected chips / reached showdown after seeing the flop."},
  WWSF:{group:"Showdown",label:"WWSF",help:"Получил фишки из банка / увидел флоп. Сюда входят выигрыши как на шоудауне, так и без него.",en:"Collected chips / saw the flop."},
  "Call vs open":{group:"Preflop",label:"Call Open Raise",help:"Колл одного открывающего рейза / решения, где нужно было доставить фишки против этого рейза.",en:"Called / faced one opening raise with chips to call."},
  "Fold vs open":{group:"Preflop",label:"Fold vs open",help:"Фолд против первого рейза / решения, где нужно было доставить фишки против этого рейза.",en:"Folded / faced one opening raise with chips to call."},
  Steal:{group:"Preflop",label:"Steal",help:"Опен-рейз с CO, BTN или SB / первые решения на этих позициях в неоткрытом банке без лимпа, когда рейз доступен.",en:"Open raises from CO, BTN or SB / first legal raise opportunities in an unopened, unlimped pot."},
  "Fold vs Steal":{group:"Preflop",label:"Fold vs Steal",help:"Фолд на блайнде против стила / решения без промежуточного колла или рейза.",en:"Blind folded / faced an unopened late-position raise without an intervening call or raise."},
  "Call vs Steal":{group:"Preflop",label:"Call vs Steal",help:"Колл на блайнде против стила / решения без промежуточного колла или рейза.",en:"Blind called / faced an unopened late-position raise without an intervening call or raise."},
  "3Bet vs Steal":{group:"Preflop",label:"3Bet vs Steal",help:"3-бет на блайнде против стила / такие же ситуации, где ререйз разрешён.",en:"Blind re-raised / same steal-defense opportunities with a legal re-raise."},
  "Turn cbet":{group:"Turn",label:"Turn C-Bet",help:"Ставка на тёрне / доступные ставки игрока, который сделал контбет на флопе и сохранил инициативу.",en:"Turn bet / legal first-bet opportunities after making the flop continuation bet and keeping initiative."},
  "River cbet":{group:"River",label:"River C-Bet",help:"Ставка на ривере / доступные ставки игрока, который продолжил контбет на тёрне и сохранил инициативу.",en:"River bet / legal first-bet opportunities after continuing on the turn and keeping initiative."},
  "Fold vs Turn cbet":{group:"Turn",label:"Fold to Turn CBet",help:"Фолд напрямую против контбета тёрна / ситуации, где надо было ответить на эту ставку без рейза между игроками.",en:"Folded / directly faced a turn continuation bet."},
  "Fold vs River cbet":{group:"River",label:"Fold to River CBet",help:"Фолд напрямую против контбета ривера / ситуации, где надо было ответить на эту ставку без рейза между игроками.",en:"Folded / directly faced a river continuation bet."},
};
for(const street of ["Flop","Turn","River"] as const) {
  const name={Flop:"флопе",Turn:"тёрне",River:"ривере"}[street];
  STATS[street+" bet"]={group:street,label:street+" Bet",help:`Поставил на ${name} / ситуации, где можно было сделать первую ставку.`,en:"Bet / could legally bet on an unbet street."};
  STATS[street+" raise"]={group:street,label:street+" Raise",help:`Рейзил на ${name} / ситуации, где был доступен рейз.`,en:"Raised / faced a wager with a legal raise."};
  STATS[street+" fold facing wager"]={group:street,label:street+" Fold vs bet",help:`Сбросил на ${name} / ситуации, где нужно было доставить фишки.`,en:"Folded / faced a wager on this street."};
}
export function Explain({label,help}:{label:string;help:string}) {
  const id=useId(),[dismissed,dismiss]=useState(false);
  return <span className="stat-help" onMouseEnter={()=>dismiss(false)}>
    <button className="stat-help-button" type="button" aria-describedby={id} onFocus={()=>dismiss(false)}
      onKeyDown={e=>{if(e.key==="Escape")dismiss(true)}}>{label}</button>
    <span id={id} role="tooltip" className="stat-help-tip" hidden={dismissed}>{help}</span>
  </span>;
}
export function frequencyHelp(key:string,hits:number,opps:number,ru=getLanguage()==="ru") {
  const def=STATS[key];
  const note=def?(ru?def.help:def.en):(ru?"Определение этого показателя зависит от записанных действий.":"Definition depends on recorded actions.");
  return note+"\n"+(ru?`Действий: ${hits}. Возможностей: ${opps}.`:`Events: ${hits}. Opportunities: ${opps}.`)
    +(opps?"":ru?" Подходящих ситуаций нет; это не 0%.":" No eligible situations; not 0%.");
}
