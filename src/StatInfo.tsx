import {getLanguage} from "./i18n";
import {useState,useRef,useLayoutEffect} from "react";
import {createPortal} from "react-dom";
import {locale} from "./i18n";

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
  Iso:{group:"Preflop",label:"Iso",help:"Рейз после лимпа / легальные рейзы в раздаче хотя бы с одним коллом до первого рейза.",en:"Raised / legal raise decisions after at least one limp and before any raise."},
  Push:{group:"Preflop",label:"Push",help:"Олл-ин рейзом / ситуации, где разрешалось рейзить.",en:"Raised all-in / legal preflop raises."},
  "Flop cbet":{group:"Flop",label:"Flop C-Bet",help:"Ставка на флопе от игрока, который последним рейзил префлоп / его возможности поставить на флопе без ставки.",en:"Continuation bet / suitable opportunities as preflop aggressor on an unbet flop."},
  "Fold vs flop cbet":{group:"Flop",label:"Fold vs Flop C-Bet",help:"Фолд в ответ на контбет флопа / случаи, когда игрок напрямую столкнулся с этим контбетом.",en:"Folded / faced the flop continuation bet directly."},
  "Flop donk":{group:"Flop",label:"Flop donk",help:"Ставка до хода префлоп-агрессора / доступные ситуации для такой ставки.",en:"Led / legal lead before the active preflop aggressor acted."},
  "Check raise":{group:"Postflop",label:"Check-raise",help:"Рейз после собственного чека / ситуации, где после чека игрок столкнулся со ставкой и мог рейзить.",en:"Raised / legal raises facing a wager after checking."},
  WTSD:{group:"Showdown",label:"WTSD",help:"Дошёл до шоудауна / увидел флоп. Не измеряет, как часто игрок выигрывает на вскрытии.",en:"Reached showdown / saw the flop."},
  "WTSD postflop":{group:"Showdown",label:"WTSD postflop",help:"Дошёл до шоудауна / увидел флоп и хотя бы раз принимал решение после флопа.",en:"Reached showdown / saw the flop and had a postflop decision."},
  "W$SD":{group:"Showdown",label:"W$SD",help:"Получил фишки на шоудауне / дошёл до шоудауна после флопа. При дележе получение части банка тоже считается.",en:"Collected chips / reached showdown after seeing the flop."},
  WWSF:{group:"Showdown",label:"WWSF",help:"Получил фишки из банка / увидел флоп. Сюда входят выигрыши как на шоудауне, так и без него.",en:"Collected chips / saw the flop."},
  "Call vs open":{group:"Preflop",label:"Call Open Raise",help:"Колл после одного записанного рейза / решения с суммой к коллу; возможны предыдущие лимпы.",en:"Called / faced exactly one recorded raise with chips to call; prior limps possible."},
  "Fold vs open":{group:"Preflop",label:"Fold vs open",help:"Фолд после одного записанного рейза / решения с суммой к коллу; возможны предыдущие лимпы.",en:"Folded / faced exactly one recorded raise with chips to call; prior limps possible."},
  Steal:{group:"Preflop",label:"Steal",help:"Опен-рейз с CO, BTN или SB / первые решения на этих позициях в неоткрытом банке без лимпа, когда рейз доступен.",en:"Open raises from CO, BTN or SB / first legal raise opportunities in an unopened, unlimped pot."},
  "Fold vs Steal":{group:"Preflop",label:"Fold vs Steal",help:"Фолд на блайнде против стила / решения без промежуточного колла или рейза.",en:"Blind folded / faced an unopened late-position raise without an intervening call or raise."},
  "Call vs Steal":{group:"Preflop",label:"Call vs Steal",help:"Колл на блайнде против стила / решения без промежуточного колла или рейза.",en:"Blind called / faced an unopened late-position raise without an intervening call or raise."},
  "3Bet vs Steal":{group:"Preflop",label:"3Bet vs Steal",help:"3-бет на блайнде против стила / такие же ситуации, где ререйз разрешён.",en:"Blind re-raised / same steal-defense opportunities with a legal re-raise."},
  "Turn cbet":{group:"Turn",label:"Turn C-Bet",help:"Ставка на тёрне / доступные ставки игрока, который сделал контбет на флопе и сохранил инициативу.",en:"Turn bet / legal first-bet opportunities after making the flop continuation bet and keeping initiative."},
  "River cbet":{group:"River",label:"River C-Bet",help:"Ставка на ривере / доступные ставки игрока, который продолжил контбет на тёрне и сохранил инициативу.",en:"River bet / legal first-bet opportunities after continuing on the turn and keeping initiative."},
  "Fold vs Turn cbet":{group:"Turn",label:"Fold to Turn CBet",help:"Фолд напрямую против контбета тёрна / ситуации, где надо было ответить на эту ставку без рейза между игроками.",en:"Folded / directly faced a turn continuation bet."},
  "Fold vs River cbet":{group:"River",label:"Fold to River CBet",help:"Фолд напрямую против контбета ривера / ситуации, где надо было ответить на эту ставку без рейза между игроками.",en:"Folded / directly faced a river continuation bet."},
};
const special: [string,StatSpec["group"],string,string,string][]=[
  ["PFR legal","Preflop","PFR when legal","Раздача с рейзом / раздача с хотя бы одной возможностью рейзить.","Hands with a raise / hands with at least one legal raise."],
  ["Raise","Preflop","Raise per opportunity","Рейз / каждое решение, где префлоп-рейз разрешён.","Raise / each recorded legal preflop raise decision."],
  ["Call push","Preflop","Call vs all-in raiser (legacy)","Колл / решения с суммой к коллу, когда последний рейзер был в олл-ине. Может включать мультивей.","Call / decisions with chips to call and the last raiser all-in. May include multiway pots."],
  ["Open push","Preflop","Open shove","Рейз на весь стек / первые решения в банке без лимпов и рейзов, где надо было доставить фишки и можно рейзить. Короткий легальный олл-ин тоже считается.","All-in raise / first decisions in an unlimped, unraised pot with chips to call and a legal raise. Includes a legal short all-in."],
  ["Rejam","Preflop","Rejam","Олл-ин ререйз / легальный ререйз против открытия без лимпов и промежуточного колла, если открывший ещё не в олл-ине.","All-in re-raise / legal re-raise facing a first-in open with no intervening call and an opener not already all-in."],
  ["Cold call","Preflop","Cold Call","Колл первого рейза без прежних добровольных вложений, если за игроком остаётся соперник с легальной возможностью ререйза. Закрывающий колл не учитывается. Малый блайнд может входить: обязательный блайнд не считается добровольным вложением.","Call / faced the first raise before voluntarily contributing, with at least one other opponent still to act who can legally re-raise. Closing calls are excluded; the small blind can qualify because the forced blind is not voluntary."],
  ["Fold vs 4bet","Preflop","Fold vs 4-Bet","Фолд / решения игрока, сделавшего 3-бет, перед прямым ответом на 4-бет с суммой к коллу.","Fold / decisions by the 3-bettor facing the 4-bet with chips to call."],
  ["Call vs 4bet","Preflop","Call vs 4-Bet","Колл / решения игрока, сделавшего 3-бет, перед прямым ответом на 4-бет с суммой к коллу.","Call / decisions by the 3-bettor facing the 4-bet with chips to call."],
  ["Call direct push","Preflop","Call direct shove","Колл / решения с суммой к коллу против последнего префлоп-рейзера в олл-ине, когда остались только он и Hero. Короткий олл-ин учитывается; принудительный блайнд — нет.","Call / decisions facing the last preflop raiser already all-in, with chips to call and only the two players still live. Includes legal short raises; excludes forced blinds."],
  ["Fold direct push","Preflop","Fold direct shove","Фолд / те же решения против прямого пуша, когда остались только Hero и рейзер.","Fold / the same direct all-in decisions with only Hero and the raiser still live."],
  ["Missed Flop cbet","Flop","Missed Flop C-Bet","Чек / первое решение префлоп-агрессора на флопе без ставок, если он мог поставить.","Check / the preflop aggressor's first decision on an unbet flop when a legal bet was available."],
  ["Delayed Turn cbet","Turn","Delayed Turn C-Bet","Ставка префлоп-агрессора / первое решение на тёрне без ставок, если на флопе ровно два игрока могли действовать и оба прочекали. Другой участник может быть в олл-ине.","Bet / the preflop aggressor's first legal betting decision on an unbet turn after exactly two players able to act checked the flop. Other live players may be all-in."],
  ["Turn probe","Turn","Turn probe","Ставка не от префлоп-агрессора / первая возможность поставить на тёрне до его хода, если на флопе ровно два игрока могли действовать и оба прочекали. Другой участник может быть в олл-ине.","Lead / the non-aggressor's first legal turn bet before the preflop aggressor acts, after exactly two players able to act checked the flop. Other live players may be all-in."],
];
for(const [key,group,label,help,en] of special) STATS[key]={group,label,help,en};
for(const [key,label,ru,en] of [
  ["Cover","Call shove · covers","Hero начал раздачу с большим стеком.","Hero started with the larger stack."],
  ["Covered","Call shove · covered","Hero начал раздачу с меньшим стеком.","Hero started with the smaller stack."],
  ["Equal","Call shove · equal","Стартовые стеки равны.","Starting stacks were equal."],
]) STATS["Call direct push · "+key]={group:"Preflop",label,help:STATS["Call direct push"].help+" "+ru+" Не означает автоматического получения баунти.",en:STATS["Call direct push"].en+" "+en+" This does not imply a bounty award."};
for(const street of ["Flop","Turn","River"] as const) {
  const name={Flop:"флопе",Turn:"тёрне",River:"ривере"}[street];
  STATS[street+" check-raise"]={group:street,label:street+" Check-Raise",help:`Рейз после своего чека на ${name} / первый ответ на ставку после чека, когда ререйз легален.`,en:"Raised / first response to a wager after checking on this street, when a re-raise was legal."};
  STATS[street+" bet"]={group:street,label:street+" Bet",help:`Поставил на ${name} / ситуации, где можно было сделать первую ставку.`,en:"Bet / could legally bet on an unbet street."};
  STATS[street+" raise"]={group:street,label:street+" Raise",help:`Рейзил на ${name} / ситуации, где был доступен рейз.`,en:"Raised / faced a wager with a legal raise."};
  STATS[street+" fold facing wager"]={group:street,label:street+" Fold vs bet",help:`Сбросил на ${name} / ситуации, где нужно было доставить фишки.`,en:"Folded / faced a wager on this street."};
}
// PokerCraft can record a nominal re-raise above every opponent’s matchable
// amount. These frequencies track the formal choice, not creation of a side pot.
for (const key of ["3bet","4bet","Push","Squeeze","Raise","PFR legal","3Bet vs Steal",
                   "Check raise","Flop check-raise","Turn check-raise","River check-raise",
                   "Flop raise","Turn raise","River raise"]) {
  STATS[key].help += " Включены номинальные возможности рейза: у соперника есть фишки, но никто не может внести больше текущей цены; прибавка полностью возвратится.";
  STATS[key].en += " Includes nominal raise opportunities when an opponent has chips left but no opponent can contribute above the current price; the full increase would be returned.";
}
export function frequency(value:number|null|undefined, digits=1, empty="—") {
  if(value==null||!Number.isFinite(value))return empty;
  const format=(n:number)=>n.toLocaleString(locale(),{minimumFractionDigits:digits,maximumFractionDigits:digits});
  return value>0&&value<10**(-digits)?"<"+format(10**(-digits))+"%":format(value)+"%";
}
export function Explain({label,help}:{label:string;help:string}) {
  return <span className="stat-help"><button className="stat-help-button" type="button" data-stat-tooltip={help} aria-label={label}>{label}</button></span>;
}
export function StatTooltipLayer() {
  const [target,setTarget]=useState<HTMLElement|null>(null),tip=useRef<HTMLSpanElement>(null);
  useLayoutEffect(()=>{
    const find=(e:Event)=>e.target instanceof Element?e.target.closest<HTMLElement>("[data-stat-tooltip]"):null;
    let timer:number|undefined;
    const clear=()=>{window.clearTimeout(timer);setTarget(null);};
    const enter=(e:Event)=>{
      const a=find(e);
      if(!a?.dataset.statTooltip)return;
      if(e.type==="focusin"){
        if(a.matches(":focus-visible")){clear();setTarget(a);}
        return;
      }
      const from=(e as PointerEvent).relatedTarget;
      if(from instanceof Node&&a.contains(from))return;
      window.clearTimeout(timer);
      timer=window.setTimeout(()=>{if(a.isConnected&&a.matches(":hover"))setTarget(a);},420);
    };
    const leave=(e:Event)=>{
      const a=find(e),next=(e as MouseEvent).relatedTarget;
      if(a&&!(next instanceof Node&&a.contains(next))){
        window.clearTimeout(timer);
        setTarget(old=>old===a?null:old);
      }
    };
    const esc=(e:KeyboardEvent)=>{if(e.key==="Escape")clear()};
    document.addEventListener("pointerover",enter);document.addEventListener("pointerout",leave);
    document.addEventListener("focusin",enter);document.addEventListener("focusout",leave);
    document.addEventListener("keydown",esc);
    document.addEventListener("pointerdown",clear,true);
    window.addEventListener("mbr-clear-tooltip",clear);
    return ()=>{window.clearTimeout(timer);document.removeEventListener("pointerdown",clear,true);document.removeEventListener("pointerover",enter);document.removeEventListener("pointerout",leave);document.removeEventListener("focusin",enter);document.removeEventListener("focusout",leave);document.removeEventListener("keydown",esc);window.removeEventListener("mbr-clear-tooltip",clear)};
  },[]);
  useLayoutEffect(()=>{
    if(!target)return;
    target.setAttribute("aria-describedby","global-stat-tooltip");
    const place=()=>{
      if(!target.isConnected||!target.getClientRects().length){setTarget(null);return;}
      if(!tip.current)return;
      const r=target.getBoundingClientRect(),el=tip.current,gap=6;
      if(r.bottom<0||r.top>innerHeight){setTarget(null);return;}
      el.style.left=Math.max(gap,Math.min(r.left,window.innerWidth-el.offsetWidth-gap))+"px";
      el.style.top=Math.max(gap,Math.min(r.top>=el.offsetHeight+gap?r.top-el.offsetHeight-gap:r.bottom+gap,window.innerHeight-el.offsetHeight-gap))+"px";
    };
    place();window.addEventListener("resize",place);window.addEventListener("scroll",place,true);
    const observer=new MutationObserver(()=>{if(!target.isConnected||!target.getClientRects().length)setTarget(null)});
    observer.observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:["hidden"]});
    return ()=>{target.removeAttribute("aria-describedby");observer.disconnect();window.removeEventListener("resize",place);window.removeEventListener("scroll",place,true)};
  },[target]);
  return target&&createPortal(<span ref={tip} id="global-stat-tooltip" role="tooltip" className="stat-help-tip portal-tip">{target.dataset.statTooltip}</span>,document.body);
}
export function frequencyHelp(key:string,hits:number,opps:number,ru=getLanguage()==="ru") {
  const def=STATS[key];
  const note=def?(ru?def.help:def.en):(ru?"Определение этого показателя зависит от записанных действий.":"Definition depends on recorded actions.");
  return note+"\n"+(ru?`Действий: ${hits}. Возможностей: ${opps}.`:`Events: ${hits}. Opportunities: ${opps}.`)
    +(opps?"":ru?" Подходящих ситуаций нет; это не 0%.":" No eligible situations; not 0%.");
}
