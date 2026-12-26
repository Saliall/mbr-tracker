import {RangeLibrary} from "./RangeLibrary";
import {useEffect,useRef,useState} from "react";
import {call,desktop} from "./data";
import {useLanguage} from "./i18n";
import type {LabSnapshot} from "./rangeLabSnapshot";
import "./range-lab.css";
const ranks="AKQJT98765432", suits="cdhs", symbols:Record<string,string>={c:"♣",d:"♦",h:"♥",s:"♠"};
const classes=Array.from(ranks,(a,i)=>Array.from(ranks,(b,j)=>i===j?a+b:i<j?a+b+"s":b+a+"o")).flat();
const deck=Array.from(ranks,r=>Array.from(suits,s=>r+s)).flat();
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
export function RangeLab({context,close}:{context?:LabSnapshot;close?:()=>void}){
 const ru=useLanguage()==="ru", tr=(e:string,r:string)=>ru?r:e, n=(s:string)=>ru?names[s]??s:en(s);
 const initialOpponents=context?.seats.filter(s=>s.name!=="Hero"&&!s.folded)??[];
 const [ranges,setRanges]=useState<string[]>(()=>[context?.hero.length===2?context.hero.join(""):"",...Array(Math.max(1,initialOpponents.length)).fill("")]);
 const [labels,setLabels]=useState(()=>["Hero",...initialOpponents.map(s=>s.position??s.name)]);
 const [active,setActive]=useState(0),[board,setBoard]=useState(context?.board.join(" ")??""),[dead,setDead]=useState("");
 const [brush,setBrush]=useState(100),[mode,setMode]=useState<"paint"|"erase">("paint"),[selected,setSelected]=useState("AA"),[highlight,setHighlight]=useState("");
 const [criterion,setCriterion]=useState("chen"),[rankOpponent,setRankOpponent]=useState(1),[rankBusy,setRankBusy]=useState(false),[percent,setPercent]=useState(15),[samples,setSamples]=useState(20000),[picker,setPicker]=useState<"board"|"dead"|null>(null);
 const [d,setD]=useState<{key:string;data?:Dist;error?:string}>(),[eq,setEq]=useState<{key:string;data?:Eq;error?:string;preview?:boolean}>(),[busy,setBusy]=useState(false);
 const [auto,setAuto]=useState(true),[view,setView]=useState<"weights"|"equity"|"category">("weights");
 const controller=useRef<AbortController|null>(null);
 const seq=useRef(0),cache=useRef(new Map<string,Eq>()),optimistic=useRef<{key:string;combos:Combo[]}|undefined>(undefined);
 const currentKey=useRef("");
 const drag=useRef<{combos:Combo[];classes:Set<string>;moved:boolean;value:number}|null>(null);
 const payloadKey=(text:string)=>JSON.stringify({range:text,ranges:ranges.map((r,i)=>i===active?text:r),active,board:cards(board),dead:cards(dead)});
 const key=payloadKey(ranges[active]),baseKey=JSON.stringify({ranges,board:cards(board),dead:cards(dead)}),equityKey=baseKey+":"+samples;
 currentKey.current=key;
 const dist=d?.key===key?d.data:undefined;
 const source=dist?.combos??(optimistic.current?.key===key?optimistic.current.combos:undefined);
 const result=eq?.key===equityKey?eq.data:undefined;
 const classEquity=result?.players[active]?.classes??{};
 const comboEquity=new Map(result?.players[active]?.combos.map(c=>[c.combo,c])??[]);
 const displayCells:Dist["classes"]=dist?.classes??{};
 if(!dist&&source)for(const c of source){const t=displayCells[c.cls]??={original:0,available:0,legal:0};t.original+=c.weight;if(c.available){t.available+=c.weight;t.legal++}}
 useEffect(()=>{const c=new AbortController();const timer=setTimeout(()=>void call<Dist>("range_lab",JSON.parse(key),c.signal).then(data=>{if(!c.signal.aborted)setD({key,data})},error=>{if(!c.signal.aborted)setD({key,error:String(error)})}),60);return()=>{clearTimeout(timer);c.abort()}},[key]);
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
 },[equityKey,auto]);
 function assign(text:string){optimistic.current=undefined;setRanges(v=>v.map((r,i)=>i===active?text:r))}
 function paint(cs:string[],value:number,rows=source){if(!rows)return;const groups=new Set(cs);
  const next=rows.map(c=>({...c,weight:groups.has(c.cls)||groups.has(c.combo)?value:c.weight})),
  text=next.filter(c=>c.weight>0).map(c=>c.combo+(c.weight===1?"":":"+String(c.weight*100))).join(",");
  optimistic.current={key:payloadKey(text),combos:next};
  setRanges(v=>v.map((r,i)=>i===active?text:r));
 }
 async function run(){stop();const id=++seq.current;void request(samples,id)}
 async function setTop(){setRankBusy(true);try{const opposing=rankOpponent===active?ranges.find((_,i)=>i!==active)??"":ranges[rankOpponent]??"";const value=await call<string>("range_lab_rank",{criterion,percent,opponent:opposing,token:"rank-"+Date.now()});if(currentKey.current===key)assign(value);}catch(e){setD({key,error:String(e)})}finally{setRankBusy(false)}}
 async function compact(){try{assign(await call<string>("range_lab",{action:"normalize",range:ranges[active]}))}catch(e){setD({key,error:String(e)})}}
 function chooseCard(c:string){const set=picker==="board"?setBoard:setDead, value=picker==="board"?cards(board):cards(dead);if(!value.includes(c)&&picker==="board"&&value.length>=5)return;set((value.includes(c)?value.filter(x=>x!==c):[...value,c]).join(" "))}
 const current=source?.filter(c=>c.cls===selected)??[];
 const matched=(c:Combo)=>{const [kind,name]=highlight.split(":");return kind==="made"?c.made===name:kind==="structure"?c.structure===name:kind==="kicker"?c.kicker_type===name:kind==="draw"?c.tags.includes(name):kind==="contribution"?c.contribution===name:false};
 const list=dist?.combos.filter(c=>matched(c)&&c.available&&c.weight>0)??[];
 const hitWeight=new Map<string,number>();for(const c of list)hitWeight.set(c.cls,(hitWeight.get(c.cls)??0)+c.weight);
 const detail=(c:Conditional|undefined)=>c?.equity==null?result?.method==="exact"?tr("No compatible deal","Нет совместимых распределений"):tr("Not sampled / waiting","Нет выборки / ожидание"):fmt(c.equity*100)+"% · "+tr("conditional probability","условная вероятность")+" "+fmt(c.probability*100)+"%"+(result?.method!=="exact"?" · n="+c.samples+" · ±"+fmt(c.bound95==null?null:c.bound95*100)+" pp":"");
 const playerName=(i:number)=>i===0?tr("Player 1","Игрок 1"):tr("Player","Игрок")+" "+(i+1);
 const cn=(i:number)=>context&&labels[i]?labels[i]:playerName(i);
 return <section className="rl-workspace">
  {close&&<header className="rl-header"><div><h2>Range Lab</h2><small>{tr("Offline range and equity study","Офлайн-анализ диапазонов и эквити")}</small></div><button className="btn" onClick={close}>{tr("← Back to replayer","← В реплеер")}</button></header>}
  {context&&<details className="panel rl-context" open><summary>{tr("Replay snapshot","Состояние из реплеера")} · {ru?actionRu[context.street]??context.street:context.street} · {tr("Pot","Банк")} {context.pot}</summary><div className="rl-seats">{context.seats.map((s,i)=><span key={i}>{s.name} {s.position??"—"} · {s.stack??"—"} {s.folded?tr("folded","фолд"):""}</span>)}</div><details><summary>{tr("Previous actions","Предыдущие действия")}</summary>{context.actions.map((a,i)=><div key={i}>{ru?actionRu[a.street]??a.street:a.street} · {a.player??""} {ru?actionRu[a.kind]??a.kind:a.kind} {a.amount??""}</div>)}</details></details>}
  {!desktop&&<p>{tr("Calculations require the desktop application.","Расчёты доступны в настольном приложении.")}</p>}
  <div className="panel rl-board">
   <label>{tr("Board (0, 3, 4, 5 cards)","Борд (0, 3, 4, 5 карт)")}<input value={board} onChange={e=>setBoard(e.target.value)} placeholder="As 7h 2c"/><span>{cards(board).map(c=><Card key={c} card={c}/>)}</span></label>
   <button className="btn" onClick={()=>setPicker(picker==="board"?null:"board")}>{tr("Board cards","Карты борда")}</button>
   <label>{tr("Dead cards","Мёртвые карты")}<input value={dead} onChange={e=>setDead(e.target.value)} placeholder="Kd Qs"/></label><button className="btn" onClick={()=>setPicker(picker==="dead"?null:"dead")}>{tr("Dead cards","Мёртвые карты")}</button>
   {picker&&<div className="rl-deck">{deck.map(c=><button type="button" key={c} aria-pressed={(picker==="board"?cards(board):cards(dead)).includes(c)} disabled={(picker==="board"?cards(dead):cards(board)).includes(c)} onClick={()=>chooseCard(c)}><Card card={c}/></button>)}</div>}
  </div>
  <div className="rl-playerbar">{ranges.map((_,i)=><span key={i}><button className="btn" aria-pressed={i===active} onClick={()=>{setActive(i);drag.current=null}}>{cn(i)}</button>{i>=2&&<button className="btn rl-remove" onClick={()=>{setRanges(v=>v.filter((_,j)=>i!==j));setLabels(v=>v.filter((_,j)=>i!==j));setActive(0)}}>×</button>}</span>)}{ranges.length<9&&<button className="btn" onClick={()=>{setRanges(v=>[...v,""]);setLabels(v=>[...v,playerName(ranges.length)]);setActive(ranges.length)}}>+ {tr("Player","Игрок")}</button>}<RangeLibrary ru={ru} text={ranges[active]} onLoad={assign} valid={!!dist&&dist.original_count>0}/></div>
  <div className="rl-columns">
   <div className="panel rl-editor">
    <div className="rl-controls"><label>{tr("Weight %","Вес %")} <input type="number" min={0} max={100} value={brush} onChange={e=>setBrush(Math.max(0,Math.min(100,+e.target.value)))}/></label>
     <button className="btn" aria-pressed={mode==="paint"} onClick={()=>setMode("paint")}>{tr("Paint","Выбор")}</button><button className="btn" aria-pressed={mode==="erase"} onClick={()=>setMode("erase")}>{tr("Erase","Исключить")}</button>
     <button className="btn" disabled={!source} onClick={()=>paint(classes.filter(x=>x.length===2),mode==="paint"?brush/100:0)}>{tr("Pairs","Пары")}</button><button className="btn" disabled={!source} onClick={()=>paint(classes.filter(x=>x.endsWith("s")),mode==="paint"?brush/100:0)}>{tr("Suited","Suited")}</button><button className="btn" disabled={!source} onClick={()=>paint(classes.filter(x=>x.endsWith("o")),mode==="paint"?brush/100:0)}>Offsuit</button><button className="btn" onClick={()=>assign(mode==="erase"?"":brush===100?"random":"random:"+brush)}>{tr("All","Все")}</button><button className="btn" onClick={()=>assign("")}>{tr("Clear","Очистить")}</button>
    </div>
    <div className="rl-controls rl-view"><button className="btn" aria-pressed={view==="weights"} onClick={()=>setView("weights")}>{tr("Weights","Веса")}</button><button className="btn" aria-pressed={view==="equity"} onClick={()=>setView("equity")}>Equity</button><button className="btn" aria-pressed={view==="category"} onClick={()=>setView("category")}>{tr("Category","Категория")}</button>
      {view==="equity"&&<span className="rl-legend">0% <i/> 100% · {result?.method==="Monte Carlo"?"MC":result?tr("Exact","Точно"):tr("Waiting","Ожидание")}</span>}
      {view==="category"&&!highlight&&<small>{tr("Select a category","Выберите категорию")}</small>}
    </div>
    <div className="rl-matrix" data-mode={view}>{classes.map(c=>{const cell=displayCells[c];const total=c.length===2?6:c.endsWith("s")?4:12;const hit=highlight&&hitWeight.has(c);const ce=classEquity[c];const share=cell?.available?(hitWeight.get(c)??0)/cell.available:0;
      const v=view==="equity"?ce?.equity:view==="category"&&highlight&&cell?.available?share:null;
      const state=!cell?.original?"none":!cell.available?"blocked":v==null?view==="equity"&&result?.method==="exact"?"incompatible":"pending":"value";
      return <button key={c} aria-label={c} aria-pressed={!!cell?.original} data-highlight={hit?"yes":undefined} data-selected={selected===c} data-value-state={state} style={{"--weight":(cell?.original??0)/total,"--available":(cell?.available??0)/total,"--heat":v==null?undefined:`hsl(${v*120},60%,${27+v*11}%)`} as React.CSSProperties} title={view==="equity"?c+" · "+detail(ce):cell?c+" · "+fmt(cell.available)+"/"+fmt(cell.original)+" "+tr("available/source","доступно/исходный") :c} onPointerDown={e=>{if(e.button===0&&source&&view==="weights")drag.current={combos:source,classes:new Set([c]),moved:false,value:mode==="paint"?brush/100:0}}}
 onPointerEnter={e=>{const b=drag.current;if(!b||!(e.buttons&1)||b.classes.has(c))return;b.classes.add(c);b.moved=true;paint([...b.classes],b.value,b.combos)}}
 onClick={()=>{setSelected(c);const b=drag.current;drag.current=null;if(view==="weights"&&!b?.moved)paint([c],mode==="paint"?brush/100:0)}} onContextMenu={e=>{e.preventDefault();setSelected(c)}}>{c}<small>{view==="weights"?cell?.original?fmt(cell.available,1):"":state==="none"?"":state==="blocked"||state==="incompatible"?"×":state==="pending"?"—":fmt((v??0)*100,0)+"%"}</small></button>})}</div>
    <p className="rl-caption">{view==="weights"?tr("Click/drag to paint · right-click to inspect · blocked combos retain original weights","ЛКМ / протяжка — вес · ПКМ — комбинации · блокеры не изменяют исходный вес"):tr("Click to inspect · × blocked/incompatible · — waiting or unsampled","Клик — комбинации · × блок/нет совместимости · — ожидание или нет выборки")}</p>
    <div className="rl-totals">{dist? <>{tr("Source","Исходный")}: <b>{dist.original_count}</b> ({fmt(dist.original_weight)}) · {tr("Available","Доступно")}: <b>{dist.available_count}</b> ({fmt(dist.available_weight)} / {dist.legal}) · {fmt(dist.legal?dist.available_weight/dist.legal*100:null)}%</>:tr("Checking…","Проверка…")}</div>
    {d?.key===key&&d.error&&<p role="alert">{local(d.error,ru)}</p>}
    <div className="rl-controls"><label>{tr("Top %","Топ %")} <input type="number" min={0} max={100} value={percent} onChange={e=>setPercent(+e.target.value)}/></label><select aria-label={tr("Ranking criterion","Критерий ранжирования")} value={criterion} onChange={e=>setCriterion(e.target.value)}><option value="chen">Chen</option><option value="random">{tr("Equity vs random","Equity vs случайной")}</option><option value="opponent">{tr("Equity vs player","Equity vs диапазона")}</option></select>{criterion==="opponent"&&<select value={rankOpponent===active?ranges.findIndex((_,i)=>i!==active):rankOpponent} onChange={e=>setRankOpponent(+e.target.value)}>{ranges.map((_,i)=>i===active?null:<option key={i} value={i}>{cn(i)}</option>)}</select>}<button className="btn" disabled={rankBusy} title={tr("Ranking, not strategy","Ранжирование, не стратегия")} onClick={()=>void setTop()}>{tr("Apply","Применить")}</button><button className="btn" onClick={()=>void compact()}>{tr("Compact notation","Свернуть запись")}</button><button className="btn" onClick={e=>{const area=e.currentTarget.closest(".rl-editor")?.querySelector("textarea");if(area){area.focus();area.select();}}}>{tr("Select text","Выделить текст")}</button></div>
    <label className="rl-input">{tr("Range text: QQ+, A5s-A2s, AKs:50, AsKs:0","Диапазон: QQ+, A5s-A2s, AKs:50, AsKs:0")}<textarea value={ranges[active]} onChange={e=>assign(e.target.value)} rows={3}/></label>
   </div>
   <div className="panel rl-detail"><h3>{tr("Combination inspector","Комбинации")} · {selected}</h3>
    <div className="rl-combos">{current.map(c=><div key={c.combo} className={c.available?"":"rl-blocked"}><Card card={c.combo.slice(0,2)}/><Card card={c.combo.slice(2)}/><button className="btn" onClick={()=>paint([c.combo],c.weight?0:brush/100)}>{c.weight?fmt(c.weight*100,1)+"%":"+"}</button><input aria-label={c.combo+" weight"} type="number" min={0} max={100} step={5} key={c.combo+":"+c.weight} defaultValue={c.weight*100} onBlur={e=>{const w=Math.max(0,Math.min(100,+e.target.value));if(w!==c.weight*100)paint([c.combo],w/100)}} onKeyDown={e=>{if(e.key==="Enter")e.currentTarget.blur()}}/>{!c.available&&<small>{tr("Blocked","Блок")}</small>}{dist&&c.structure&&<small>{n(c.structure)} {c.kicker&&"· "+c.kicker+" ("+n(c.kicker_type??"")+")"}</small>}{view==="equity"&&c.weight>0&&c.available&&<small className="rl-combo-equity" title={detail(comboEquity.get(c.combo))}>{comboEquity.get(c.combo)?.equity==null?"—":fmt(comboEquity.get(c.combo)!.equity!*100)+"%"}{result?.method==="Monte Carlo"&&" · n="+(comboEquity.get(c.combo)?.samples??0)}</small>}{dist&&((c.straight_outs?.length??0)+(c.flush_outs?.length??0)>0)&&<small title={[...new Set([...c.straight_outs,...c.flush_outs])].join(" · ")+ " · "+tr("Structural completions, not winning outs","Структурные ауты, не гарантируют победу")}>{c.straight_outs.length?tr("Straight","Стрит")+" "+c.straight_outs.length+" ":""}{c.flush_outs.length?tr("Flush","Флеш")+" "+c.flush_outs.length:""}</small>}</div>)}</div>
    <h3>{tr("Board distribution","Попадание в борд")}</h3>{!cards(board).length?<p>{tr("Choose a flop, turn or river","Выберите флоп, тёрн или ривер")}</p>:<>
      {([["Made hands","Готовые руки",dist?.made,"made"],["Pair / trips structure","Структура пар / трипсов",dist?.structures,"structure"],["Kickers (one pair)","Кикеры (одна пара)",dist?.kickers,"kicker"],["Best-five contribution","Участие карманных карт",dist?.contributions,"contribution"],["Draws (overlap)","Дро (пересекаются)",dist?.draws,"draw"]] as const).map(([e,r,rows,kind])=><div key={e}><h4>{tr(e,r)}</h4>{rows?.map(x=><button className="rl-category" key={x.name} aria-pressed={highlight===kind+":"+x.name} onClick={()=>{setHighlight(highlight===kind+":"+x.name?"":kind+":"+x.name);setView("category")}}><i style={{width:fmt(x.percent,2)+"%"}}/><span>{n(x.name)}</span><b>{fmt(x.weight)} · {fmt(x.percent,1)}%</b></button>)}{!rows?.length&&<small>—</small>}</div>)}
      {highlight&&<details open><summary>{n(highlight.split(":")[1])} · {list.length} {tr("combos","комб.")}</summary><div className="rl-matched">{list.map(c=><button key={c.combo} onClick={()=>setSelected(c.cls)}>{c.combo} {fmt(c.weight*100,0)}%</button>)}</div></details>}</>}
   </div>
  <section className="panel rl-equity"><h3>Equity</h3><div className="rl-controls"><label>{tr("MC samples","MC выборок")} <input type="number" min={1000} max={200000} step={5000} value={samples} onChange={e=>setSamples(+e.target.value)}/></label><label className="rl-auto"><input type="checkbox" checked={auto} onChange={e=>setAuto(e.target.checked)}/>{tr("Auto","Авто")}</label><button className="btn primary" disabled={!validInput||!desktop} onClick={()=>void run()}>{tr("Refine","Уточнить")}</button>{busy&&<button className="btn" onClick={stop}>{tr("Cancel","Отменить")}</button>} {busy&&<small role="status">{tr("Calculating…","Расчёт…")}</small>}{!validInput&&<small>{tr("Enter valid cards and all ranges","Задайте карты и все диапазоны")}</small>}</div>
   {eq?.key===equityKey&&eq.error&&<p role="alert">{local(eq.error,ru)}</p>}
   {result&&<><p>{result.method==="exact"?tr("Exact","Точно"):eq?.preview?tr("Monte Carlo preview","Предварительный Monte Carlo"):"Monte Carlo"} · {result.table?tr("exact preflop table","точная префлоп-таблица"):result.iterations+" "+tr("evaluations","вычислений")}</p>{result.bound95!=null&&<small>{tr("95% conservative margin per player","95% консервативная граница на игрока")}: ±{fmt(result.bound95*100)} pp</small>}
    <div className="rl-eq-bar">{result.players.map((p,i)=><span key={i} style={{width:p.equity*100+"%",background:["#357cd9","#cf8659","#5caf83","#9674d8","#b6aa5e"][i%5]}} title={cn(i)+": "+fmt(p.equity*100)+"%"}/>)}</div>
    {result.players.map((p,i)=><div className="rl-eq-row" key={i}><b>{cn(i)}</b><strong>{fmt(p.equity*100)}%</strong><span>{tr("Win","Победа")} {fmt(p.win*100)}% · {tr("Tie","Делёж")} {fmt(p.tie*100)}% · {tr("Loss","Проигрыш")} {fmt(p.loss*100)}%</span>{p.stderr!==null&&<small>SE {fmt(p.stderr*100)} pp</small>}<button className="btn" onClick={()=>{setActive(i);setView("equity")}}>{tr("Heatmap","Карта equity")}</button></div>)}</>}
  </section>
  </div>
 </section>
}
