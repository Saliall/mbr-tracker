import {useHandGrid} from "./feltarc/useHandGrid";
import {RangeComposition} from "./feltarc/RangeComposition";
import {filtered,compatible,matches,passing,freeze,type Line} from "./continuation";
import { MatrixFill } from "./MatrixFill";
import {Undo2,Redo2,Settings2} from "lucide-react";
import {rangePercent,cardInput,changeSlot,categoryRank,historyFor,editRange,stepRange,strokeWeight,exactHand,toggleCard,validSelection,completedPick,matrixClasses as classes,type CardPickerKind} from "./rangeLabUI";
import {RangeLibrary} from "./RangeLibrary";
import {useEffect,useRef,useState} from "react";
import {call,desktop} from "./data";
import {useLanguage} from "./i18n";
import type {LabSnapshot} from "./rangeLabSnapshot";
import "./range-lab.css";
const ranks="AKQJT98765432", suits="cdhs", symbols:Record<string,string>={c:"♣",d:"♦",h:"♥",s:"♠"};
const deck=Array.from(suits,s=>Array.from(ranks,r=>r+s)).flat();
type Combo={combo:string;cls:string;weight:number;available:boolean;made:string|null;structure:string|null;tags:string[];kicker:string|null;kicker_type:string|null;straight_outs:string[];flush_outs:string[];contribution:string|null};
type Cat={name:string;weight:number;percent:number|null};
type Dist={classes:Record<string,{original:number;available:number;legal:number}>;combos:Combo[];original_weight:number;available_weight:number;original_count:number;available_count:number;legal:number;made:Cat[];draws:Cat[];structures:Cat[];kickers:Cat[];contributions:Cat[]};
type Conditional={equity:number|null;probability:number;samples:number;stderr:number|null;bound95:number|null};
type Eq={method:string;iterations:number;seed:number|null;table:boolean;bound95:number|null;players:{equity:number;win:number;tie:number;loss:number;stderr:number|null;combos:({combo:string}&Conditional)[];classes:Record<string,Conditional>}[]};
const names:Record<string,string>={high_card:"Старшая карта",pair:"Пара",two_pair:"Две пары",trips:"Трипс",straight:"Стрит",flush:"Флеш",full_house:"Фулл-хаус",quads:"Каре",straight_flush:"Стрит-флеш",top_pair:"Топ-пара",middle_pair:"Средняя пара",bottom_pair:"Нижняя пара",pocket_pair:"Карманная пара между рангами",overpair:"Оверпара",underpair:"Андерпара",board_pair:"Пара на столе",set:"Сет",board_trips:"Трипс на столе",board_two_pair:"Две пары на столе",one_hole_two_pair:"Одна пара с карманными картами",two_hole_two_pair:"Обе пары с карманными картами",flush_draw:"Флеш-дро",backdoor_flush:"Бэкдорное флеш-дро",gutshot:"Гатшот",open_ended:"OESD",double_gutshot:"Двойной гатшот",backdoor_straight:"Бэкдорное стрит-дро",combo_draw:"Комбо-дро",multi_rank_draw:"Многовариантное стрит-дро",top_kicker:"Топ-кикер",other_kicker:"Другой играющий кикер",unused_kicker:"Кикер не играет",pocket_plus_board:"Карманная пара + пара борда",board_pair_plus_hole:"Пара борда + попадание",board_plays:"Играет борд",one_hole_used:"Одна карманная карта",two_holes_used:"Обе карманные карты"};
const en=(s:string)=>s.replace(/_/g," ");
const actionRu:Record<string,string>={blinds:"Блайнды и анте",preflop:"Префлоп",flop:"Флоп",turn:"Тёрн",river:"Ривер",start:"Начало",street:"Улица",folds:"Фолд",checks:"Чек",calls:"Колл",bets:"Бет",raises:"Рейз","small blind":"Малый блайнд","big blind":"Большой блайнд","the ante":"Анте",return:"Возврат"};
const errors:Record<string,string>={"Invalid range text":"Некорректный диапазон","Invalid range weight":"Некорректный вес","Range weights must be in [0,100]":"Вес должен быть от 0 до 100","Board must have 0, 3, 4 or 5 cards":"Борд: допустимо 0, 3, 4 или 5 карт","Missing or repeated known cards":"Некорректные или повторяющиеся карты","At least one range is empty after blockers":"Хотя бы один диапазон пуст после блокеров","No disjoint deals support these ranges":"Нет совместимых комбинаций без повторения карт","Too few compatible deals":"Слишком мало совместимых комбинаций для заданной точности","Samples 1000–200000":"Выборка от 1000 до 200000","Percent must be in [0,100]":"Процент должен быть от 0 до 100"};
const local=(error:string,ru:boolean)=>{const s=error.replace(/^Error: /,"");return ru?(errors[s]??s):s};
const cards=(s:string)=>s.trim().split(/[,\s]+/).filter(Boolean);
const fmt=(x:number|null|undefined,d=2)=>x==null?"—":x.toFixed(d);
function Card({card}:{card:string}){return <span className={"rl-card suit-"+card[1]}>{card[0]}{symbols[card[1]]}</span>}
export type ReplayRangeDraft={text:string;label?:string}[];
export function RangeLab({context,close,initialRanges,replayDraft,onReplayDraft,sourceAction}:{replayDraft?:ReplayRangeDraft;onReplayDraft?:(draft:ReplayRangeDraft)=>void;sourceAction?:string;context?:LabSnapshot;close?:()=>void;initialRanges?:string[]}){
 const ru=useLanguage()==="ru", tr=(e:string,r:string)=>ru?r:e, n=(s:string)=>ru?names[s]??s:en(s);
 const initialOpponents=context?.seats.filter(s=>s.name!=="Hero"&&!s.folded)??[];
 const [edits,setEdits]=useState(()=>(replayDraft?.map(p=>p.text)??initialRanges??[context?.hero.length===2?context.hero.join(""):"",...Array(Math.max(1,initialOpponents.length)).fill("")]).map(historyFor));
 const ranges=edits.map(h=>h.text);
 const textEditing=useRef(false);
 const [labels,setLabels]=useState(()=>(replayDraft?.map(p=>p.label))??[context?.seats.find(s=>s.name==="Hero")?.position?"Hero · "+context.seats.find(s=>s.name==="Hero")!.position:"Hero",...initialOpponents.map(s=>s.position??s.name)]);
 const [active,setActive]=useState(()=>!sourceAction&&exactHand(ranges[0]).length&&ranges[1]===""?1:0),[board,setBoard]=useState(context?.board.join(" ")??""),[dead,setDead]=useState("");
 const [brush,setBrush]=useState(100),[mode,setMode]=useState<"paint"|"erase">("paint"),[picked,setSelected]=useState(""),[peek,setPeek]=useState(""),[highlight,setHighlight]=useState("");
 const [criterion,setCriterion]=useState("chen"),[rankOpponent,setRankOpponent]=useState(1),[rankBusy,setRankBusy]=useState(false),[percent,setPercent]=useState(15),[samples,setSamples]=useState(20000),[picker,setPicker]=useState<CardPickerKind|null>(null);
 const [draft,setDraft]=useState<string[]>([]),[cardText,setCardText]=useState(""),[inspector,setInspector]=useState(false),[advanced,setAdvanced]=useState(false),[textOpen,setTextOpen]=useState(false),[statsTab,setStatsTab]=useState<"main"|"detail">("main"),[hover,setHover]=useState(""),[matchesOpen,setMatchesOpen]=useState(false),[snapshotOpen,setSnapshotOpen]=useState(false);
 useEffect(()=>{onReplayDraft?.(edits.map((p,i)=>({text:p.text,label:labels[i]})))},[edits,labels]);
 const [d,setD]=useState<{key:string;data?:Dist;error?:string}>(),[eq,setEq]=useState<{key:string;data?:Eq;error?:string;preview?:boolean}>(),[busy,setBusy]=useState(false);
 const [auto,setAuto]=useState(true),[view,setView]=useState<"weights"|"equity"|"category">("weights");
 const controller=useRef<AbortController|null>(null);
 const seq=useRef(0),cache=useRef(new Map<string,Eq>()),optimistic=useRef<{key:string;combos:Combo[]}|undefined>(undefined);
 const currentKey=useRef("");
 const drag=useRef<{combos:Combo[];classes:Set<string>;value:number;changed:boolean}|null>(null);
 const [line,setLine]=useState<Line>();
 const [all,setAll]=useState(false);
 const [undoReset,setUndoReset]=useState<{edits:typeof edits;labels:typeof labels;active:number;board:string;dead:string;line:Line|undefined;all:boolean;view:typeof view;highlight:string;picked:string;peek:string;rankOpponent:number}|null>(null);
 const generation=useRef(0), [epoch,setEpoch]=useState(0), rankController=useRef<AbortController|null>(null);
 const [anchor,setAnchor]=useState({left:8,top:100});
 function invalidate(){
   generation.current++;setEpoch(generation.current);stop();rankController.current?.abort();setRankBusy(false);
   optimistic.current=undefined;drag.current=null;cache.current.clear();setD(undefined);setEq(undefined);
   setPicker(null);setInspector(false);setTextOpen(false);setMatchesOpen(false);setSnapshotOpen(false);setHover("");
 }
 function resetWorkspace(){
   setUndoReset({edits,labels,active,board,dead,line,all,view,highlight,picked,peek,rankOpponent});
   invalidate();setEdits([historyFor(""),historyFor("")]);setLabels(["Hero"]);setActive(0);
   setBoard("");setDead("");setLine(undefined);setAll(false);setView("weights");setHighlight("");setSelected("");setPeek("");setRankOpponent(1);
 }
 function restoreWorkspace(){
   if(!undoReset)return;
   invalidate();const u=undoReset;setEdits(u.edits);setLabels(u.labels);setActive(u.active);setBoard(u.board);setDead(u.dead);
   setLine(u.line);setAll(u.all);setView(u.view);setHighlight(u.highlight);setSelected(u.picked);setPeek(u.peek);setRankOpponent(u.rankOpponent);setUndoReset(null);
 }
 const contextKey=JSON.stringify([ranges,dead]);
 const live=line&&compatible(line,cards(board),contextKey);
 const locked=live&&line.enabled&&line.player===active;
 const effective=filtered(ranges,cards(board),contextKey,line);
 const payloadKey=(text:string)=>JSON.stringify({range:text,ranges:effective.map((r,i)=>i===active?text:r),active,board:cards(board),dead:cards(dead)});
 const key=payloadKey(effective[active]),baseKey=JSON.stringify({ranges:effective,board:cards(board),dead:cards(dead)}),equityKey=baseKey+":"+samples;
 currentKey.current=key;
 const dist=d?.key===key?d.data:undefined;
 const source=dist?.combos??(optimistic.current?.key===key?optimistic.current.combos:undefined);
 const result=eq?.key===equityKey?eq.data:undefined;
 const classEquity=result?.players[active]?.classes??{};
 const comboEquity=new Map(result?.players[active]?.combos.map(c=>[c.combo,c])??[]);
 const displayCells:Dist["classes"]=dist?.classes??{};
 if(!dist&&source)for(const c of source){const t=displayCells[c.cls]??={original:0,available:0,legal:0};t.original+=c.weight;if(c.available){t.available+=c.weight;t.legal++}}
 useEffect(()=>{const c=new AbortController();const g=generation.current;const timer=setTimeout(()=>void call<Dist>("range_lab",JSON.parse(key),c.signal).then(data=>{if(!c.signal.aborted&&generation.current===g)setD({key,data})},error=>{if(!c.signal.aborted&&generation.current===g)setD({key,error:String(error)})}),60);return()=>{clearTimeout(timer);c.abort()}},[key,epoch]);
 function stop(){seq.current++;controller.current?.abort();setBusy(false)}
 const validInput=ranges.every(r=>r.trim())&&[0,3,4,5].includes(cards(board).length)&&Number.isInteger(samples)&&samples>=1000&&samples<=200000;
 async function request(amount:number,id:number):Promise<Eq|undefined>{
   if(seq.current!==id||!validInput)return;
   const ck=baseKey+":"+amount,stored=cache.current.get(baseKey+":exact")??cache.current.get(ck);
   if(stored){setEq({key:equityKey,data:stored,preview:stored.method!=="exact"&&amount<samples});setBusy(false);return stored}
   controller.current?.abort();const c=new AbortController();controller.current=c;setBusy(true);
   try{const data=await call<Eq>("range_lab_equity",{...JSON.parse(baseKey),samples:amount,token:"range-lab-"+Date.now()+"-"+id,seed:42},c.signal);
     if(!c.signal.aborted&&seq.current===id){cache.current.set(data.method==="exact"?baseKey+":exact":ck,data);while(cache.current.size>10)cache.current.delete(cache.current.keys().next().value!);setEq({key:equityKey,data,preview:data.method!=="exact"&&amount<samples});return data}
   }catch(error){if(!c.signal.aborted&&seq.current===id)setEq({key:equityKey,error:String(error)})}finally{if(!c.signal.aborted&&seq.current===id)setBusy(false)}
 }
 useEffect(()=>{
   controller.current?.abort();const id=++seq.current;setBusy(false);let refine:ReturnType<typeof setTimeout>|undefined;
   const timer=setTimeout(async()=>{if(!auto||!validInput||seq.current!==id)return;
     // Exact light calculations finish in the first request. For heavier
     // Monte Carlo, show an independent 5k preview then refine if still current.
     const full=cache.current.get(equityKey)??cache.current.get(baseKey+":exact");
     if(full){setEq({key:equityKey,data:full});return}
     const first=await request(Math.min(samples,5000),id);
     if(first?.method==="Monte Carlo"&&samples>5000&&seq.current===id)refine=setTimeout(()=>{if(seq.current===id)void request(samples,id)},250);
   },140);
   return()=>{clearTimeout(timer);if(refine)clearTimeout(refine);if(seq.current===id){seq.current++;controller.current?.abort()}}
 },[equityKey,auto,epoch]);
 function change(text:string,index=active,continuation=false){
   setEdits(v=>v.map((h,i)=>i===index?editRange(h,text,continuation):h));
 }
 function assign(text:string){optimistic.current=undefined;change(text)}
 function step(redo:boolean){
   if(locked)return;
   drag.current=null;optimistic.current=undefined;
   setEdits(v=>v.map((h,i)=>i===active?stepRange(h,redo):h));
 }
 useEffect(()=>{
   const release=()=>{drag.current=null};
   const shortcut=(e:KeyboardEvent)=>{
     if(e.defaultPrevented||!(e.ctrlKey||e.metaKey)||e.altKey||!["KeyZ","KeyY"].includes(e.code))return;
     if(e.target instanceof HTMLElement&&e.target.closest("input,textarea,select,[contenteditable=true]"))return;
     if(workspace.current?.querySelector(".rl-tool-shade,.rl-lib-menu"))return;
     e.preventDefault();step(e.code==="KeyY"||e.shiftKey);
   };
   window.addEventListener("keydown",shortcut);
   window.addEventListener("pointerup",release);
   window.addEventListener("pointercancel",release);
   window.addEventListener("blur",release);
   return ()=>{
     window.removeEventListener("keydown",shortcut);
     window.removeEventListener("pointerup",release);
     window.removeEventListener("pointercancel",release);
     window.removeEventListener("blur",release);
   };
 },[active,locked]);
 function startStroke(c:string){
   if(locked||!source||displayView!=="weights")return;
   const value=mode==="paint"?strokeWeight(source,c,brush/100):0;
   drag.current={combos:source,classes:new Set([c]),value,changed:false};
   setSelected(c);drag.current.changed=paint([c],value);
 }
 function paint(cs:string[],value:number,rows=source,continuation=false){if(locked||!rows)return false;const groups=new Set(cs);
  const next=rows.map(c=>({...c,weight:groups.has(c.cls)||groups.has(c.combo)?value:c.weight})),
  text=next.filter(c=>c.weight>0).map(c=>c.combo+(c.weight===1?"":":"+rangePercent(c.weight))).join(",");
  if(!rows.some((c,i)=>c.weight!==next[i].weight))return false;
  optimistic.current={key:payloadKey(text),combos:next};
  change(text,active,continuation);return true;
 }
 async function run(){stop();const id=++seq.current;void request(samples,id)}
 async function setTop(){const g=generation.current;rankController.current?.abort();const ctrl=new AbortController();rankController.current=ctrl;setRankBusy(true);try{const opposing=rankOpponent===active?ranges.find((_,i)=>i!==active)??"":ranges[rankOpponent]??"";const value=await call<string>("range_lab_rank",{criterion,percent,opponent:opposing,token:"rank-"+Date.now()},ctrl.signal);if(generation.current===g&&currentKey.current===key)assign(value);}catch(e){if(!ctrl.signal.aborted&&generation.current===g)setD({key,error:String(e)})}finally{if(generation.current===g)setRankBusy(false)}}
 async function compact(){const g=generation.current;try{const value=await call<string>("range_lab",{action:"normalize",range:ranges[active]});if(generation.current===g&&currentKey.current===key)assign(value)}catch(e){if(generation.current===g)setD({key,error:String(e)})}}
 const hero=exactHand(ranges[0]??"");
 const pickerBlocked=picker==="hero"?[...cards(board),...cards(dead),...ranges.slice(1).flatMap(exactHand)]:picker==="board"?[...cards(dead),...ranges.flatMap(exactHand)]:[...cards(board),...ranges.flatMap(exactHand)];
 const [slot,setSlot]=useState<number|null>(null);
 function openPicker(kind:CardPickerKind,element?:EventTarget){
   const target=element instanceof HTMLElement?element.closest(".rl-cardstrip"):null;
   const box=target?.getBoundingClientRect();
   setAnchor({left:Math.max(8,Math.min(box?.left??8,innerWidth-460)),top:Math.min(box?.bottom??100,innerHeight-280)+4});
   const cs=kind==="hero"?hero:cards(kind==="board"?board:dead);
   const index=element instanceof HTMLElement&&element.parentElement?.classList.contains("rl-cardstrip")
     ?Array.from(element.parentElement.children).indexOf(element):-1;
   const quick=index>=0&&(index<cs.length||(kind==="board"&&cs.length>=3&&index===cs.length));
   setSlot(quick?index:null);setDraft(cs);setCardText(cs.join(" "));setPicker(kind);
 }
 function stage(cs:string[]){
   setSlot(null);setDraft(cs);setCardText(cs.join(" "));
 }
 function applyCards(cs:string[]){
   if(!picker||!validSelection(picker,cs)||cs.some(c=>pickerBlocked.includes(c)))return;
   if(picker==="hero"){
     if(cs.join("")!==hero.join(""))change(cs.join("")+(cs.length&&hero.length?ranges[0].trim().match(/:[^:]+$/)?.[0]??"":"").toString(),0);
     if(!cs.length)setActive(0);
     else if(active===0&&!ranges[1].trim())setActive(1);
   }else if(picker==="board"){
     if(cs.join(" ")!==board){
       setBoard(cs.join(" "));setHighlight("");setHover("");
       if(view==="category")setView("weights");
     }
   }else setDead(cs.join(" "));
   setPicker(null);
 }
 function pickCard(c:string){
   if(slot!==null&&!draft.includes(c)){
     const updated=changeSlot(draft,slot,c,pickerBlocked);
     if(updated!==draft)applyCards(updated);
   }else {
     const next=toggleCard(draft,c,pickerBlocked,picker==="hero"?2:picker==="board"?5:52);
     if(next.length>draft.length&&completedPick(picker!,next))applyCards(next);
     else stage(next);
   }
 }
 const effectiveHighlight=highlight||hover,displayView=hover&&!highlight?"category":view;
 const handGrid=useHandGrid();
 const workspace=useRef<HTMLElement|null>(null);
 useEffect(()=>{const trigger=document.activeElement instanceof HTMLElement?document.activeElement:null;
  const root=document.getElementById("root"),old=root?.inert;
  if(root&&!root.contains(workspace.current))root.inert=true;
  const focusable=()=>Array.from(workspace.current?.querySelectorAll<HTMLElement>("button:not(:disabled),[href],input:not(:disabled),select:not(:disabled),textarea:not(:disabled),[tabindex='0']")??[]).filter(el=>!!el.getClientRects().length);
  (workspace.current?.querySelector<HTMLButtonElement>(".rl-cardstrip")??focusable()[0])?.focus({preventScroll:true});
  const tab=(e:KeyboardEvent)=>{if(e.key!=="Tab")return;const popup=workspace.current?.querySelector<HTMLElement>(".rl-tool-shade")??(window.innerWidth<1250?workspace.current?.querySelector<HTMLElement>(".rl-lib-box"):null),els=popup?Array.from(popup.querySelectorAll<HTMLElement>("button:not(:disabled),input:not(:disabled),select:not(:disabled),textarea:not(:disabled)")).filter(el=>!!el.getClientRects().length):focusable(),first=els[0],last=els[els.length-1];if(!first||!last)return;const at=document.activeElement;
   if(e.shiftKey&&(at===first||!els.includes(at as HTMLElement))){e.preventDefault();last.focus()}else if(!e.shiftKey&&(at===last||!els.includes(at as HTMLElement))){e.preventDefault();first.focus()}
  };window.addEventListener("keydown",tab,true);return()=>{window.removeEventListener("keydown",tab,true);if(root&&old!==undefined)root.inert=old;if(trigger?.isConnected)trigger.focus({preventScroll:true})};
 },[]);

 useEffect(()=>{const keydown=(e:KeyboardEvent)=>{if(e.key!=="Escape")return;
  if(picker)setPicker(null);else if(inspector)setInspector(false);else if(textOpen)setTextOpen(false);else if(matchesOpen)setMatchesOpen(false);else if(advanced)setAdvanced(false);else if(snapshotOpen)setSnapshotOpen(false);else return;
  e.preventDefault();e.stopPropagation();
 };window.addEventListener("keydown",keydown);return()=>window.removeEventListener("keydown",keydown)},[picker,inspector,textOpen,matchesOpen,advanced,snapshotOpen]);

 const selected=picked||source?.find(c=>c.weight>0&&c.weight<1)?.cls||source?.find(c=>c.weight>0)?.cls||"AA";
 const preview=peek||selected;
 const previewRows=source?.filter(c=>c.cls===preview)??[];
 const current=source?.filter(c=>c.cls===selected)??[];
 const keys=effectiveHighlight.split("|").filter(Boolean);
 const matched=(c:Combo)=>matches(c,keys,all);
 const list=passing(dist?.combos??[],keys,all);
 const pinned=list;
 const mass=list.reduce((v,c)=>v+c.weight,0);
 const last=line?.steps.at(-1);
 const canAppend=!line||!!(locked&&last&&last.board.length<cards(board).length);
 function clearPick(){setHighlight("");setHover("");setView("weights");setMatchesOpen(false)}
 function applyStep(){
   if(!dist||!highlight||!list.length||!canAppend)return;
   const step=freeze(list,cards(board),keys,all,dist.available_weight);
   setLine({player:active,context:contextKey,enabled:true,steps:[...line?.steps??[],step]});
   clearPick();
 }
 function rollback(index:number){
   setLine(line&&index?{...line,steps:line.steps.slice(0,index)}:undefined);
   clearPick();
 }
 const hitWeight=new Map<string,number>();for(const c of list)hitWeight.set(c.cls,(hitWeight.get(c.cls)??0)+c.weight);
 const detail=(c:Conditional|undefined)=>c?.equity==null?result?.method==="exact"?tr("No compatible deal","Нет совместимых распределений"):tr("Not sampled / waiting","Нет выборки / ожидание"):fmt(c.equity*100)+"% · "+tr("conditional probability","условная вероятность")+" "+fmt(c.probability*100)+"%"+(result?.method!=="exact"?" · n="+c.samples+" · ±"+fmt(c.bound95==null?null:c.bound95*100)+" pp":"");
 const playerName=(i:number)=>i===0?tr("Player 1","Игрок 1"):tr("Player","Игрок")+" "+(i+1);
 const cn=(i:number)=>sourceAction&&i===0?sourceAction:context&&labels[i]?labels[i]:i===0&&hero.length?"Hero":playerName(i);
 const currentStreet=cards(board).length===5?tr("River","Ривер"):cards(board).length===4?tr("Turn","Тёрн"):cards(board).length===3?tr("Flop","Флоп"):tr("Preflop","Префлоп");
 const palette=["#72f3cc","#82afff","#f1b577","#b39aef","#dbce7d","#e98eb0","#81bcd4","#e88b79","#99b384"];
 const title=(i:number)=>cn(i)+(exactHand(ranges[i]??"").length?" · "+exactHand(ranges[i]).map(c=>c[0]+symbols[c[1]]).join(" "):"");
 function pin(kind:string,name:string){
   const key=kind+":"+name,selected=new Set(highlight.split("|").filter(Boolean));
   if(selected.has(key))selected.delete(key);else selected.add(key);
   setHighlight([...selected].join("|"));setView(selected.size?"category":"weights");setHover("");setMatchesOpen(false);
 }
 const category=(x:Cat,kind:string)=><button className={"rl-category "+(kind==="draw"?"rl-draw":"")} key={x.name} data-category={kind+":"+x.name} aria-pressed={highlight.split("|").includes(kind+":"+x.name)} onMouseEnter={()=>setHover(kind+":"+x.name)} onMouseLeave={()=>setHover("")} onFocus={()=>setHover(kind+":"+x.name)} onBlur={()=>setHover("")} onClick={()=>pin(kind,x.name)} title={tr("Click to include or remove","Клик — добавить или убрать")}>
 <i style={{width:fmt(x.percent,2)+"%"}}/><span>{kind==="made"&&x.name==="trips"?tr("Three of a kind","Сет / трипс"):n(x.name)}</span><small>{fmt(x.weight,1)}</small><b>{fmt(x.percent,1)}%</b></button>;
 const group=(title:string,rows:Cat[]|undefined,kind:string)=><div className="rl-stat-group"><h4>{title}<span>{tr("Combos · %","Комб. · %")}</span></h4>{rows?.length?[...rows].sort((a,b)=>categoryRank(a.name)-categoryRank(b.name)).map(x=>category(x,kind)):<small className="rl-muted">—</small>}</div>;
 return <section ref={workspace} className="rl-workspace" data-filtered={!!locked} data-preflop={!board} data-range-lab="ux-refinement" role="dialog" aria-modal="true" aria-label="Range Lab">
  <header className="rl-header"><div className="rl-heading"><i className="fa-signet" aria-hidden="true"/><strong>Range Lab</strong>{context&&<button className="rl-plain rl-snapshot-button" onClick={()=>setSnapshotOpen(!snapshotOpen)}>{tr("Replay","Реплеер")} · {ru?actionRu[context.street]??context.street:context.street} · {tr("Pot","Банк")} {context.pot} ▾</button>}</div>
   <div className="rl-header-actions"><button className="btn rl-reset" onClick={resetWorkspace}>{tr("Reset all","Сбросить всё")}</button>{undoReset&&<button className="btn" onClick={restoreWorkspace}>{tr("Undo reset","Отменить сброс")}</button>}<RangeLibrary ru={ru} player={cn(active)} color={palette[active]} text={ranges[active]}
     onLoad={text=>{
       if(currentKey.current!==key||generation.current!==epoch)return false;
       assign(text);setSelected("");setHighlight("");setHover("");setView("weights");return true;
     }} valid={!!dist&&dist.original_count>0}/>{close&&<button className="btn rl-back" onClick={close}>{sourceAction?"← Strategy Lab":context?tr("← Back to replayer","← В реплеер"):tr("← Tracker","← В трекер")}</button>}</div>
  </header>
  {context&&snapshotOpen&&<div className="rl-popover rl-snapshot"><div className="rl-pop-head"><strong>{tr("Decision snapshot","Состояние решения")}</strong><button className="btn" onClick={()=>setSnapshotOpen(false)}>×</button></div><div className="rl-seats">{context.seats.map(s=><span key={s.name}>{s.name} {s.position??"—"} · {s.stack??"—"} {s.folded?tr("folded","фолд"):""}</span>)}</div><h4>{tr("Previous actions","Предыдущие действия")}</h4>{context.actions.map((a,i)=><div key={i}>{ru?actionRu[a.street]??a.street:a.street} · {a.player??""} {ru?actionRu[a.kind]??a.kind:a.kind} {a.amount??""}</div>)}</div>}
  <div className="rl-board">
   <div className="rl-cardgroup"><div className="rl-cardgroup-label">Hero <small>{hero.length?tr("Hand","Рука"):ranges[0].trim()?tr("Range","Диапазон"):tr("Optional","Не задана")}</small></div><button className="rl-cardstrip" aria-label={tr("Hero cards","Карты Hero")} title={tr("Click a card to replace it","Нажмите карту для быстрой замены")} onClick={e=>openPicker("hero",e.target)}>{[0,1].map(i=>hero[i]?<Card key={i} card={hero[i]}/>:<span className="rl-slot" key={i}>+</span>)}</button></div>
   <div className="rl-cardgroup rl-boardgroup"><div className="rl-cardgroup-label">{tr("Board","Борд")} <small>{currentStreet}</small></div><button className="rl-cardstrip" aria-label={tr("Board cards","Карты борда")} title={tr("Click a card to replace it","Нажмите карту для быстрой замены")} onClick={e=>openPicker("board",e.target)}>{Array.from({length:5},(_,i)=>cards(board)[i]?<Card key={i} card={cards(board)[i]}/>:<span className={"rl-slot "+(i===3?"rl-turn":i===4?"rl-river":"")} key={i}>{i===3?"T":i===4?"R":"+"}</span>)}</button></div>
   <div className="rl-cardgroup rl-deadgroup"><div className="rl-cardgroup-label">{tr("Dead cards","Мёртвые карты")} <small>{cards(dead).length}</small></div><button className="rl-cardstrip" aria-label={tr("Dead cards","Мёртвые карты")} onClick={e=>openPicker("dead",e.target)}>{cards(dead).slice(0,4).map(c=><Card key={c} card={c}/>)}{cards(dead).length>4&&<span>+{cards(dead).length-4}</span>}<span className="rl-slot">+</span></button></div>
   <div className="rl-playerbar" aria-label={tr("Participants","Участники")}>{ranges.map((_,i)=><span key={i} className="rl-player"><button className="btn" aria-pressed={i===active} onClick={()=>{setActive(i);setSelected("");setHover("");setHighlight("");if(view==="category")setView("weights");drag.current=null}} title={title(i)}><i style={{background:palette[i]}}/>{cn(i)}</button>{i>=2&&<button className="rl-remove" title={tr("Remove player","Убрать игрока")} onClick={()=>{setLine(undefined);setEdits(v=>v.filter((_,j)=>i!==j));setLabels(v=>v.filter((_,j)=>i!==j));setActive(a=>a===i?0:a>i?a-1:a);setRankOpponent(a=>a===i?0:a>i?a-1:a)}}>×</button>}</span>)}{ranges.length<9&&<button className="btn" aria-label={tr("Add player","Добавить игрока")} onClick={()=>{setEdits(v=>[...v,historyFor("")]);setLabels(v=>Array.from({length:ranges.length+1},(_,i)=>v[i]??playerName(i)));setActive(ranges.length)}}>+</button>}</div>
  </div>
  <div className="rl-columns">
   <section className="rl-editor">
    <div className="rl-panel-heading"><h3><i className="rl-player-mark" style={{background:palette[active]}}/>{locked?tr("Continuation","Продолжение"):tr("Starting range","Диапазон")} <strong>{cn(active)}</strong></h3>
    <div className="rl-history" hidden={!!locked}>{[false,true].map(redo=>{
      const label=redo?tr("Redo","Повторить")+" (Ctrl+Y)":tr("Undo","Отменить")+" (Ctrl+Z)";
      return <button key={label} aria-label={label} title={label} disabled={!!locked||!(redo?edits[active].future:edits[active].past).length} onClick={()=>step(redo)}>{redo?<Redo2 size={16}/>:<Undo2 size={16}/>}</button>
    })}</div><span>{dist?fmt(dist.original_weight/1326*100,1)+"%":"—"}</span></div>
    <div className="rl-controls rl-tools" hidden={!!locked}><label>{tr("Weight","Вес")} <input aria-label={tr("Paint weight","Вес кисти")} type="number" min={0} max={100} value={brush} onFocus={e=>e.target.select()} onChange={e=>{setBrush(Math.max(0,Math.min(100,+e.target.value)));setMode("paint")}}/>%</label>
    <div className="rl-presets">{[25,50,75,100].map(w=><button className="btn" key={w} aria-pressed={brush===w&&mode==="paint"} onClick={()=>{setBrush(w);setMode("paint")}}>{w}</button>)}</div><button className="btn" aria-pressed={mode==="paint"} onClick={()=>setMode("paint")}>{tr("Paint","Выбор")}</button><button className="btn" aria-pressed={mode==="erase"} onClick={()=>setMode("erase")}>{tr("Erase","Искл.")}</button>
    <button className="btn" disabled={!source} onClick={()=>paint(classes.filter(x=>x.length===2),mode==="paint"?brush/100:0)}>{tr("Pairs","Пары")}</button><button className="btn" disabled={!source} onClick={()=>paint(classes.filter(x=>x.endsWith("s")),mode==="paint"?brush/100:0)} title={tr("Suited","Одномастные")}>s</button><button className="btn" disabled={!source} onClick={()=>paint(classes.filter(x=>x.endsWith("o")),mode==="paint"?brush/100:0)} title={tr("Offsuit","Разномастные")}>o</button><button className="btn" onClick={()=>assign(mode==="erase"?"":brush===100?"random":"random:"+brush)}>{tr("All","Все")}</button><button className="btn" onClick={()=>assign("")}>{tr("Clear","Сброс")}</button></div>
    {locked&&<div className="rl-locked">{tr("Filtered range","Диапазон продолжения")}<button className="btn" onClick={()=>rollback(0)}>{tr("Edit original","К исходному диапазону")}</button></div>}
    <div className="rl-controls rl-view"><button className="btn" aria-pressed={displayView==="weights"} onClick={()=>{setView("weights");setHighlight("");setHover("")}}>{tr("Weights","Веса")}</button><button className="btn" aria-pressed={displayView==="equity"} onClick={()=>{setView("equity");setHover("");setHighlight("")}}>Equity</button><button className="btn" aria-pressed={displayView==="category"} disabled={!highlight} title={tr("Pin a row in Board distribution","Закрепите строку в «Попадании в борд»")} onClick={()=>{setView("category");setHover("")}}>{tr("Category","Категория")}</button><button className="btn rl-suits" onClick={()=>{setSelected(selected);setInspector(true)}}>{tr("Suits","Масти")} · {selected}</button>{displayView==="equity"&&<span className="rl-legend">0 <i/>100%</span>}{displayView==="category"&&effectiveHighlight&&<small className="rl-active-category">{n(effectiveHighlight.split(":")[1])}</small>}</div>
    <div className="rl-matrix-wrap"><div className="rl-matrix" onPointerLeave={()=>setPeek("")} data-mode={displayView}>{classes.map((c,index)=>{const cell=displayCells[c];const total=c.length===2?6:c.endsWith("s")?4:12;const hit=displayView==="category"&&hitWeight.has(c);const ce=classEquity[c];const share=cell?.available?(hitWeight.get(c)??0)/cell.available:0;
      const v=displayView==="equity"?ce?.equity:displayView==="category"&&effectiveHighlight&&cell?.available?share:null;
      const state=!cell?.original?"none":!cell.available?"blocked":v==null?displayView==="equity"&&result?.method==="exact"?"incompatible":"pending":"value";
      return <button key={c} {...handGrid(index)} onFocus={()=>{handGrid(index).onFocus();setPeek(c)}} onBlur={()=>setPeek("")} aria-label={c} aria-pressed={!!cell?.original} data-highlight={hit?"yes":undefined} data-selected={preview===c} data-value-state={state} style={{"--weight":(cell?.original??0)/total,"--available":(cell?.available??0)/total,"--heat":v==null||displayView!=="equity"?undefined:`hsl(${v*120},60%,${27+v*11}%)`} as React.CSSProperties} title={displayView==="equity"?c+" · "+detail(ce):cell?c+" · "+fmt(cell.available)+"/"+fmt(cell.original)+" "+tr("available/source","доступно/исходный"):c}
      onPointerDown={e=>{if(e.button===0)startStroke(c)}}
      onPointerEnter={e=>{setPeek(c);const b=drag.current;if(!b||!(e.buttons&1)||b.classes.has(c))return;
        b.classes.add(c);setSelected(c);b.changed=paint([...b.classes],b.value,b.combos,b.changed)||b.changed}}
      onClick={e=>{if(locked||displayView!=="weights"){setSelected(c);setInspector(true)}
        else if(e.detail===0){startStroke(c);drag.current=null}}} onContextMenu={e=>{e.preventDefault();setSelected(c);setInspector(true)}}>
        {displayView==="weights"&&!!cell?.original&&<MatrixFill parts={[
          {fraction:cell.available/total},{fraction:(cell.original-cell.available)/total,blocked:true}
        ]}/>}
        {displayView==="category"&&v!=null&&<MatrixFill parts={[{fraction:v,color:"#956916"}]}/>}
        {c}<small>{displayView==="weights"?cell?.original?(!cell.available?"×":cell.available<total?(cell.available/total<.005?"<1":cell.available/total>=.995?">99":fmt(cell.available/total*100,0))+"%":""):"":state==="none"?"":state==="blocked"||state==="incompatible"?"×":state==="pending"?"—":fmt((v??0)*100,0)+"%"}</small></button>})}</div></div>
    <div className="rl-totals" title={dist?tr("Unweighted source / available combos","Число конкретных комбинаций: исходное / доступное")+": "+dist.original_count+" / "+dist.available_count:""}>{dist?<><span>{(locked?tr("Filtered","После фильтра"):tr("Source","Исходный"))} <b>{fmt(dist.original_weight,1)}</b></span><span>{tr("Available","Доступно")} <b>{fmt(dist.available_weight,1)}</b> / {dist.legal}</span><b>{fmt(dist.legal?dist.available_weight/dist.legal*100:null,1)}%</b></>:tr("Checking…","Проверка…")}</div>
    {d?.key===key&&d.error&&<small role="alert">{local(d.error,ru)}</small>}
    <div className="rl-controls rl-top" hidden={!!locked}><label>{tr("Top","Топ")} <input type="range" min={0} max={100} step={.5} value={percent} onChange={e=>setPercent(+e.target.value)} aria-label={tr("Top percentage slider","Слайдер топ %")}/></label><input aria-label={tr("Top percentage","Топ %")} type="number" min={0} max={100} value={percent} onChange={e=>setPercent(Math.max(0,Math.min(100,+e.target.value)))}/>%<select aria-label={tr("Ranking criterion","Критерий ранжирования")} value={criterion} onChange={e=>setCriterion(e.target.value)}><option value="chen">Chen</option><option value="random">{tr("vs random","vs случайной")}</option><option value="opponent">{tr("vs player","vs диапазона")}</option></select>{criterion==="opponent"&&<select value={rankOpponent===active?ranges.findIndex((_,i)=>i!==active):rankOpponent} onChange={e=>setRankOpponent(+e.target.value)}>{ranges.map((_,i)=>i===active?null:<option key={i} value={i}>{cn(i)}</option>)}</select>}<button className="btn" disabled={rankBusy} title={tr("Ranking, not strategy","Ранжирование, не стратегия")} onClick={()=>void setTop()}>{tr("Apply","Применить")}</button><button className="btn" onClick={()=>{textEditing.current=false;setTextOpen(true)}}>{tr("Range text","Текст")}</button></div>
    <div className="rl-caption">{displayView==="category"?tr("Cell % = share of this class matching the category · Click for suits","% в ячейке — доля класса в категории · Клик — масти"):displayView==="equity"?tr("Conditional equity · × blocked or incompatible · — no sample","Equity класса · × блок или несовместимость · — нет выборки"):tr("Available weight / class · Hatched = blocked · Right-click for suits","Вес от класса · Штриховка — блокеры · ПКМ — масти")}</div>
   </section>
   {!board&&<RangeComposition cells={dist?.classes} name={cn(active)}/>}
   <section className="rl-detail" hidden={!board}>
    <div className="rl-panel-heading"><h3>{board?tr("Board distribution","Попадание в борд"):tr("Hand vs range","Рука против диапазона")}</h3><span>{cn(active)}</span></div>
    <div className="rl-tabs" hidden={!board}><button className="btn" aria-pressed={statsTab==="main"} onClick={()=>setStatsTab("main")}>{tr("Made & draws","Руки и дро")}</button><button className="btn" aria-pressed={statsTab==="detail"} onClick={()=>setStatsTab("detail")}>{tr("Details","Подробности")}</button></div>
    <div className="rl-stat-scroll">{!cards(board).length?<div className="rl-empty-board"><small className="rl-muted">{tr("Choose a flop in the top bar to see made hands and draws.","Выберите флоп в верхней панели для анализа готовых рук и дро.")}</small></div>:statsTab==="main"?<>{group(tr("Made hands","Готовые руки"),dist?.made,"made")}{dist?.structures.some(x=>["top_pair","middle_pair","bottom_pair","overpair","underpair","set"].includes(x.name))&&<div className="rl-pair-quick">{group(tr("Key structures","Основные структуры"),dist.structures.filter(x=>["top_pair","middle_pair","bottom_pair","overpair","underpair","set"].includes(x.name)),"structure")}</div>}{group(tr("Draws · overlapping","Дро · пересекаются"),dist?.draws,"draw")}</>:<>{group(tr("Pair / trips structure","Структура пар / трипсов"),dist?.structures,"structure")}{group(tr("Kickers (one pair)","Кикеры (одна пара)"),dist?.kickers,"kicker")}{group(tr("Best-five contribution","Участие карманных карт"),dist?.contributions,"contribution")}</>}</div>
    {cards(board).length>=3&&(canAppend||highlight)&&<div className="rl-continue">
      <select className="btn" value={all?"all":"any"} onChange={e=>setAll(e.target.value==="all")} aria-label={tr("Combine filters","Объединение категорий")}>
        <option value="any">{tr("Any (OR)","Любая (ИЛИ)")}</option><option value="all">{tr("All (AND)","Все (И)")}</option>
      </select>
      {highlight&&<button className="btn" onClick={()=>setMatchesOpen(true)} title={tr("Physical combos","Физических комбинаций")+" · "+list.length}>
        {fmt(mass,2)} / {fmt(dist?.available_weight??0,2)} · {fmt(dist?.available_weight?100*mass/dist.available_weight:0,2)}%
      </button>}
      {highlight&&<button className="btn" onClick={clearPick} aria-label={tr("Clear categories","Снять выбор")}>×</button>}
      {canAppend&&<button className="btn primary rl-apply-filter" disabled={!highlight||!list.length} onClick={applyStep}>{tr("Filter","Фильтр")} · {currentStreet}</button>}
    </div>}
    {line&&<div className="rl-line" role="status">
      <b>{cn(line.player)} · {fmt(line.steps[0]?.base??0,1)} → {fmt(line.steps.at(-1)?.mass??0,1)}</b>
      {live?<button className="btn rl-toggle-filter" aria-pressed={line.enabled} onClick={()=>{setLine({...line,enabled:!line.enabled});clearPick()}}>
       {line.enabled?tr("Filter on","Фильтр вкл."):tr("Filter off","Фильтр выкл.")}</button>:
       <span>{tr("Filter paused · cards or ranges changed","Фильтр приостановлен · изменены карты или диапазоны")}</span>}
      {line.steps.map((st,i)=><button key={i} className="btn rl-rollback" title={st.board.join(" ")+" · "+st.categories.map(k=>n(k.split(":")[1])).join(st.all?" ∩ ":" ∪ ")+" · "+tr("Undo from this street","Отменить с этой улицы")} onClick={()=>rollback(i)}>
       {[tr("Flop","Флоп"),tr("Turn","Тёрн"),tr("River","Ривер")][st.board.length-3]} {fmt(st.mass/st.base*100,2)}% ×</button>)}
    </div>}
   </section>
   <section className="rl-equity" data-equity-method={result?.method} data-equity-iterations={result?.iterations} data-equity-preview={eq?.preview===true}>
     <div className="rl-panel-heading"><h3>{tr("Equity","Эквити")} · {currentStreet}</h3><button className="btn" aria-label={tr("Calculation settings","Настройки расчёта")} onClick={()=>setAdvanced(true)}><Settings2 size={15}/></button></div>
     <div className="rl-eq-status" title={tr("Approximate results: 95% conservative margin per player","Приближение: 95% консервативная граница на игрока")}>{busy?<span className="rl-live" role="status">{result?.method==="Monte Carlo"?tr("MC · refining","MC · уточнение")+ (result.bound95!=null?" · ±"+fmt(result.bound95*100)+" pp":""):tr("Calculating…","Расчёт…")}</span>:result?<span className="rl-live">{result.method==="exact"?tr("Exact","Точно"):eq?.preview?tr("MC preview","MC · предварительно"):tr("Monte Carlo","Monte Carlo")}{result.bound95!=null&&" · ±"+fmt(result.bound95*100)+" pp"}</span>:<small>{validInput?tr("Waiting for calculation","Ожидание расчёта"):ranges.some(s=>!s.trim())?tr("Missing range","Нужен диапазон")+" · "+ranges.map((s,i)=>s.trim()?"":cn(i)).filter(Boolean).join(", "):tr("Check sample size","Проверьте размер выборки")}</small>}</div>
     {eq?.key===equityKey&&eq.error&&<p role="alert">{local(eq.error,ru)}</p>}
     {result&&<><div className="rl-eq-bar">{result.players.map((p,i)=><span key={i} style={{width:p.equity*100+"%",background:palette[i]}} title={title(i)+": "+fmt(p.equity*100)+"%"}/>)}</div><div className="rl-eq-players">{result.players.map((p,i)=><button className="rl-eq-row" key={i} aria-pressed={active===i} onClick={()=>{setActive(i);setView("equity");setHover("");setHighlight("")}} title={tr("Show equity matrix","Показать карту equity")}><span className="rl-eq-name"><i style={{background:palette[i]}}/>{cn(i)}</span><strong style={{color:palette[i]}}>{fmt(p.equity*100)}%</strong><span className="rl-wtl"><span title={tr("Win %","Победа, %")}>{tr("Win","Поб.")} <b>{fmt(p.win*100,1)}</b></span><span title={tr("Tie %","Делёж, %")}>{tr("Tie","Дел.")} <b>{fmt(p.tie*100,1)}</b></span><span title={tr("Loss %","Проигрыш, %")}>{tr("Loss","Проигр.")} <b>{fmt(p.loss*100,1)}</b></span></span></button>)}</div></>}
     <div className="rl-eq-actions"><label className="rl-auto"><input type="checkbox" checked={auto} onChange={e=>setAuto(e.target.checked)}/>{tr("Auto","Авто")}</label><button className="btn primary" disabled={!validInput||!desktop} onClick={()=>void run()}>{!result?tr("Calculate","Рассчитать"):tr("Refine","Уточнить")}</button>{busy&&<button className="btn" onClick={stop}>{tr("Cancel","Отмена")}</button>}</div>
     {ranges.length<=3&&<div className="rl-preview">
       <div className="rl-preview-title"><strong>{preview}</strong>
        <span>{tr("Available","Доступно")} {fmt(displayCells[preview]?.available,1)} / {fmt(displayCells[preview]?.original,1)}</span>
        <button className="rl-plain" onClick={()=>{setSelected(preview);setInspector(true)}}>{tr("Edit","Править")}</button>
       </div>
       <div className="rl-preview-label">{tr("Combo · weight","Комбинация · вес")} {classEquity[preview]?.equity!=null&&<b title={detail(classEquity[preview])}>Equity {fmt(classEquity[preview].equity!*100,1)}%</b>}</div>
       <div className="rl-mini-grid">{previewRows.map(c=>
         <div key={c.combo} className={!c.available?"blocked":!c.weight?"empty":displayView==="category"&&matched(c)?"match":""}>
          <Card card={c.combo.slice(0,2)}/><Card card={c.combo.slice(2)}/>
          <span>{Number((c.weight*100).toFixed(1))}%</span>
          {!c.available&&<b title={tr("Blocked","Заблокировано")}>×</b>}
         </div>)}</div>
     </div>}
     <div className="rl-eq-guide"><div><i className="rl-key-fill"/>{tr("Selected weight","Вес диапазона")}</div><div><i className="rl-key-block"/>{tr("Blocked cards","Блокеры")}</div><div><i className="rl-key-category"/>{tr("Category match","Попадание в категорию")}</div></div>
   </section>
  </div>
  {picker&&<div className="rl-tool-shade rl-picker-layer" onMouseDown={e=>{if(e.target===e.currentTarget)setPicker(null)}}><div role="dialog" style={{left:anchor.left,top:anchor.top}} className="rl-popover rl-picker" aria-label={tr("Choose cards","Выбор карт")}>
   <div className="rl-pop-head"><strong>{picker==="board"?tr("Board","Борд"):picker==="hero"?"Hero":tr("Dead cards","Мёртвые карты")}</strong><button className="btn" onClick={()=>setPicker(null)}>×</button></div>
   <div className="rl-picker-current">
    {draft.map((c,i)=><button key={i} title={tr("Remove card","Убрать карту")} data-target={slot===i}
     onClick={()=>stage(draft.filter((_,j)=>i!==j))}>{deck.includes(c)?<Card card={c}/>:<span>?</span>}</button>)}
    {slot===draft.length&&<span className="rl-slot">{slot===3?"T":"R"}</span>}
    {!draft.length&&<small>{picker==="hero"&&ranges[0].trim()?tr("A hand replaces Player 1’s range","Рука заменит диапазон игрока 1"):tr("No cards selected","Карты не выбраны")}</small>}
    {slot!==null&&<button className="btn" onClick={()=>setSlot(null)}>{tr("Edit all","Изменить все")}</button>}
   </div>
   {slot!==null&&<small className="rl-quick-note">{slot===draft.length?tr("Pick the next card to apply immediately","Выберите следующую карту — она сразу появится на борде"):tr("A new card immediately replaces the outlined card","Новая карта сразу заменит выделенную")}</small>}
   <div className="rl-deck">{deck.map(c=><button type="button" key={c} aria-label={c} aria-pressed={draft.includes(c)}
    disabled={!draft.includes(c)&&(pickerBlocked.includes(c)||(slot===null&&draft.length>=(picker==="hero"?2:picker==="board"?5:52)))}
    onClick={()=>pickCard(c)}><Card card={c}/></button>)}</div>
   <div className="rl-controls"><label>{tr("Card text","Карты")} <input aria-label={tr("Card text","Текст карт")} value={cardText}
    onChange={e=>{setSlot(null);setCardText(e.target.value);setDraft(cardInput(e.target.value))}}
    onKeyDown={e=>{if(e.key==="Enter")applyCards(draft)}}/></label>
    <button className="btn" onClick={()=>stage([])}>{tr("Clear","Очистить")}</button>
    <button className="btn primary" disabled={!validSelection(picker,draft)||draft.some(c=>pickerBlocked.includes(c))} onClick={()=>applyCards(draft)}>{tr("Apply","Применить")}</button>
    {draft.some(c=>pickerBlocked.includes(c))?<small role="alert">{tr("Card already in use","Карта уже занята")}</small>:
     !validSelection(picker,draft)&&<small role="alert">{picker==="board"?tr("Use 0, 3, 4 or 5 distinct cards","Нужно 0, 3, 4 или 5 разных карт"):picker==="hero"?tr("Use two distinct cards","Выберите две разные карты"):tr("Check cards","Проверьте карты")}</small>}
   </div>
  </div></div>}
  {inspector&&<div className="rl-tool-shade" onMouseDown={e=>{if(e.target===e.currentTarget)setInspector(false)}}><div className="rl-popover rl-inspector" role="dialog" aria-label={tr("Suit combinations","Мастевые комбинации")}><div className="rl-pop-head"><strong>{selected} · {tr("Suits & weights","Масти и веса")}</strong><button className="btn" onClick={()=>setInspector(false)}>×</button></div><div className="rl-controls rl-class-weights"><span>{tr("Whole class","Весь класс")}</span>
    {[0,25,50,75,100].map(w=><button className="btn" key={w} disabled={!!locked} aria-pressed={!!current.length&&current.every(c=>c.weight===w/100)} onClick={()=>paint([selected],w/100)}>{w}%</button>)}</div>
    <div className="rl-combos">{current.map(c=><div key={c.combo} className={!c.available?"rl-blocked":displayView==="category"&&c.weight&&matched(c)?"rl-row-match":""}><Card card={c.combo.slice(0,2)}/><Card card={c.combo.slice(2)}/><button disabled={!!locked} className="btn" onClick={()=>paint([c.combo],c.weight?0:brush/100)}>{c.weight?fmt(c.weight*100,1)+"%":"+"}</button><input disabled={!!locked} aria-label={c.combo+" weight"} type="number" min={0} max={100} step={5} key={c.combo+":"+c.weight} onFocus={e=>e.target.select()} defaultValue={Number((c.weight*100).toFixed(10))} onBlur={e=>{const w=Math.max(0,Math.min(100,+e.target.value));if(Math.abs(w-c.weight*100)>1e-9)paint([c.combo],w/100)}} onKeyDown={e=>{if(e.key==="Enter")e.currentTarget.blur()}}/>{!c.available&&<small>{tr("Blocked","Блок")}</small>}{dist&&c.structure&&<small>{n(c.structure)} {c.kicker&&"· "+c.kicker+" ("+n(c.kicker_type??"")+")"}</small>}{c.weight>0&&c.available&&result&&<small className="rl-combo-equity" title={detail(comboEquity.get(c.combo))}>{comboEquity.get(c.combo)?.equity==null?"—":fmt(comboEquity.get(c.combo)!.equity!*100)+"%"}{result?.method==="Monte Carlo"&&" · n="+(comboEquity.get(c.combo)?.samples??0)}</small>}{dist&&((c.straight_outs?.length??0)+(c.flush_outs?.length??0)>0)&&<small title={[...new Set([...c.straight_outs,...c.flush_outs])].join(" · ")+" · "+tr("Structural completions, not winning outs","Структурные ауты, не гарантируют победу")}>{c.straight_outs.length?tr("Straight","Стрит")+" "+c.straight_outs.length+" ":""}{c.flush_outs.length?tr("Flush","Флеш")+" "+c.flush_outs.length:""}</small>}</div>)}</div><small>{tr("Click a percentage to remove · + restores brush weight · Blockers preserve weights","Клик по % исключает комбинацию · + вернёт вес кисти · Блокеры не меняют веса")}</small></div></div>}
  {matchesOpen&&<div className="rl-tool-shade" onMouseDown={e=>{if(e.target===e.currentTarget)setMatchesOpen(false)}}><div className="rl-popover rl-match-popup" role="dialog"><div className="rl-pop-head"><strong>{keys.map(k=>n(k.split(":")[1])).join(all?" ∩ ":" ∪ ")} · {pinned.length}</strong><button className="btn" onClick={()=>setMatchesOpen(false)}>×</button></div><div className="rl-matched">{pinned.map(c=><button key={c.combo} onClick={()=>{setSelected(c.cls);setMatchesOpen(false);setInspector(true)}}>{c.combo} {fmt(c.weight*100,1)}%</button>)}</div></div></div>}
  {textOpen&&<div className="rl-tool-shade" onMouseDown={e=>{if(e.target===e.currentTarget)setTextOpen(false)}}><div className="rl-popover rl-text-popup" role="dialog"><div className="rl-pop-head"><strong>{tr("Range text","Текст диапазона")} · {cn(active)}</strong><button className="btn" onClick={()=>setTextOpen(false)}>×</button></div><label className="rl-input">{tr("QQ+, A5s-A2s, AKs:50, AsKs:0","QQ+, A5s-A2s, AKs:50, AsKs:0")}<textarea value={ranges[active]} onFocus={()=>{textEditing.current=false}} onChange={e=>{change(e.target.value,active,textEditing.current);textEditing.current=true}} rows={6}/></label><div className="rl-controls"><button className="btn" onClick={()=>void compact()}>{tr("Compact notation","Свернуть запись")}</button><button className="btn" onClick={e=>{const a=e.currentTarget.closest(".rl-text-popup")?.querySelector("textarea");a?.focus();a?.select()}}>{tr("Select text","Выделить текст")}</button><button className="btn primary" onClick={()=>setTextOpen(false)}>{tr("Done","Готово")}</button></div></div></div>}
  {advanced&&<div className="rl-tool-shade" onMouseDown={e=>{if(e.target===e.currentTarget)setAdvanced(false)}}><div className="rl-popover rl-settings" role="dialog"><div className="rl-pop-head"><strong>{tr("Calculation settings","Настройки расчёта")}</strong><button className="btn" onClick={()=>setAdvanced(false)}>×</button></div><label>{tr("MC samples","MC выборок")} <input type="number" min={1000} max={200000} step={5000} value={samples} onChange={e=>setSamples(+e.target.value)}/></label>{result&&<><p>{result.method} · {result.table?tr("Preflop table","Префлоп-таблица"):result.iterations+" "+tr("evaluations","вычислений")}</p>{result.bound95!=null&&<p>{tr("95% conservative margin per player","95% консервативная граница на игрока")}: ±{fmt(result.bound95*100)} pp</p>}{result.players.map((p,i)=>p.stderr!=null&&<p key={i}>{cn(i)} · SE {fmt(p.stderr*100)} pp</p>)}</>}<button className="btn primary" onClick={()=>{setAdvanced(false);void run()}} disabled={!validInput}>{tr("Refine","Уточнить")}</button></div></div>}
 </section>
}

