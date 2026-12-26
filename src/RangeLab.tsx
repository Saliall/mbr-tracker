import {useEffect,useRef,useState} from "react";
import {call,desktop} from "./data";
import {useLanguage} from "./i18n";
import type {LabSnapshot} from "./rangeLabSnapshot";
import "./range-lab.css";
const ranks="AKQJT98765432", suits="cdhs", symbols:Record<string,string>={c:"♣",d:"♦",h:"♥",s:"♠"};
const classes=Array.from(ranks,(a,i)=>Array.from(ranks,(b,j)=>i===j?a+b:i<j?a+b+"s":b+a+"o")).flat();
const deck=Array.from(ranks,r=>Array.from(suits,s=>r+s)).flat();
type Combo={combo:string;cls:string;weight:number;available:boolean;made:string|null;structure:string|null;tags:string[];kicker:string|null;kicker_type:string|null};
type Cat={name:string;weight:number;percent:number|null};
type Dist={classes:Record<string,{original:number;available:number;legal:number}>;combos:Combo[];original_weight:number;available_weight:number;original_count:number;available_count:number;legal:number;made:Cat[];draws:Cat[];structures:Cat[];kickers:Cat[]};
type Eq={method:string;iterations:number;seed:number|null;table:boolean;bound95:number|null;players:{equity:number;win:number;tie:number;loss:number;stderr:number|null;combos:{combo:string;equity:number|null;samples:number;stderr:number|null}[]}[]};
const names:Record<string,string>={high_card:"Старшая карта",pair:"Пара",two_pair:"Две пары",trips:"Трипс",straight:"Стрит",flush:"Флеш",full_house:"Фулл-хаус",quads:"Каре",straight_flush:"Стрит-флеш",top_pair:"Топ-пара",middle_pair:"Средняя пара",bottom_pair:"Нижняя пара",pocket_pair:"Карманная пара между рангами",overpair:"Оверпара",underpair:"Андерпара",board_pair:"Пара на столе",set:"Сет",board_trips:"Трипс на столе",board_two_pair:"Две пары на столе",one_hole_two_pair:"Одна пара с карманными картами",two_hole_two_pair:"Обе пары с карманными картами",flush_draw:"Флеш-дро",backdoor_flush:"Бэкдорное флеш-дро",gutshot:"Гатшот",open_ended:"OESD",double_gutshot:"Двойной гатшот",backdoor_straight:"Бэкдорное стрит-дро",combo_draw:"Комбо-дро",multi_rank_draw:"Многовариантное стрит-дро",top_kicker:"Топ-кикер",other_kicker:"Другой играющий кикер",unused_kicker:"Кикер не играет",pocket_plus_board:"Карманная пара + пара борда",board_pair_plus_hole:"Пара борда + попадание"};
const en=(s:string)=>s.replace(/_/g," ");
const actionRu:Record<string,string>={blinds:"Блайнды и анте",preflop:"Префлоп",flop:"Флоп",turn:"Тёрн",river:"Ривер",start:"Начало",street:"Улица",folds:"Фолд",checks:"Чек",calls:"Колл",bets:"Бет",raises:"Рейз","small blind":"Малый блайнд","big blind":"Большой блайнд","the ante":"Анте",return:"Возврат"};
const errors:Record<string,string>={"Invalid range text":"Некорректный диапазон","Invalid range weight":"Некорректный вес","Range weights must be in [0,100]":"Вес должен быть от 0 до 100","Board must have 0, 3, 4 or 5 cards":"Борд: допустимо 0, 3, 4 или 5 карт","Missing or repeated known cards":"Некорректные или повторяющиеся карты","At least one range is empty after blockers":"Хотя бы один диапазон пуст после блокеров","No disjoint deals support these ranges":"Нет совместимых комбинаций без повторения карт","Too few compatible deals":"Слишком мало совместимых комбинаций для заданной точности","Samples 1000–200000":"Выборка от 1000 до 200000","Percent must be in [0,100]":"Процент должен быть от 0 до 100"};
const local=(error:string,ru:boolean)=>{const s=error.replace(/^Error: /,"");return ru?(errors[s]??s):s};
const savedKey="mbr-range-lab-v1";
function saved():Record<string,string>{try {return JSON.parse(localStorage.getItem(savedKey)||"{}")}catch{return {}}}
const cards=(s:string)=>s.trim().split(/[,\s]+/).filter(Boolean);
const fixed=(text:string)=>{const m=text.trim().match(/^([2-9TJQKA][cdhs])([2-9TJQKA][cdhs])(?::([0-9.]+)%?)?$/i);return m&&(!m[3]||+m[3]>0)?[m[1],m[2]].map(c=>c[0].toUpperCase()+c[1].toLowerCase()):[]};
const fmt=(x:number|null|undefined,d=2)=>x==null?"—":x.toFixed(d);
function Card({card}:{card:string}){return <span className={"rl-card suit-"+card[1]}>{card[0]}{symbols[card[1]]}</span>}
export function RangeLab({context,close}:{context?:LabSnapshot;close?:()=>void}){
 const ru=useLanguage()==="ru", tr=(e:string,r:string)=>ru?r:e, n=(s:string)=>ru?names[s]??s:en(s);
 const initialOpponents=context?.seats.filter(s=>s.name!=="Hero"&&!s.folded)??[];
 const [ranges,setRanges]=useState<string[]>(()=>[context?.hero.length===2?context.hero.join(""):"",...Array(Math.max(1,initialOpponents.length)).fill("")]);
 const [labels,setLabels]=useState(()=>["Hero",...initialOpponents.map(s=>s.position??s.name)]);
 const [active,setActive]=useState(0),[board,setBoard]=useState(context?.board.join(" ")??""),[dead,setDead]=useState("");
 const [brush,setBrush]=useState(100),[mode,setMode]=useState<"paint"|"erase">("paint"),[selected,setSelected]=useState("AA"),[highlight,setHighlight]=useState("");
 const [preset,setPreset]=useState(""),[library,setLibrary]=useState(saved),[percent,setPercent]=useState(15),[samples,setSamples]=useState(20000),[picker,setPicker]=useState<"board"|"dead"|null>(null);
 const [d,setD]=useState<{key:string;data?:Dist;error?:string}>(),[eq,setEq]=useState<{key:string;data?:Eq;error?:string}>(),[busy,setBusy]=useState(false);
 const controller=useRef<AbortController|null>(null);
 const drag=useRef<{combos:Combo[];classes:Set<string>;moved:boolean;value:number}|null>(null);
 const blockers=[...cards(dead),...new Set(ranges.flatMap((r,i)=>i===active?[]:fixed(r)).filter(c=>!cards(dead).includes(c)))];
 const key=JSON.stringify({range:ranges[active],board:cards(board),dead:blockers}), equityKey=JSON.stringify({ranges,board:cards(board),dead:cards(dead),samples});
 const dist=d?.key===key?d.data:undefined;
 const result=eq?.key===equityKey?eq.data:undefined;
 useEffect(()=>{const c=new AbortController();const timer=setTimeout(()=>void call<Dist>("range_lab",JSON.parse(key),c.signal).then(data=>setD({key,data}),error=>{if(!c.signal.aborted)setD({key,error:String(error)})}),80);return()=>{clearTimeout(timer);c.abort()}},[key]);
 useEffect(()=>{controller.current?.abort();setBusy(false);return()=>controller.current?.abort()},[equityKey]);
 function assign(text:string){setRanges(v=>v.map((r,i)=>i===active?text:r))}
 function paint(cs:string[],value:number,source=dist?.combos){if(!source)return; const groups=new Set(cs); assign(source.map(c=>({id:c.combo,w:groups.has(c.cls)||groups.has(c.combo)?value:c.weight})).filter(c=>c.w>0).map(c=>c.id+(c.w===1?"":":"+Number((c.w*100).toPrecision(12)))).join(","))}
 async function run(){controller.current?.abort();const c=new AbortController();controller.current=c;setBusy(true);setEq(undefined);
  try{const data=await call<Eq>("range_lab_equity",{...JSON.parse(equityKey),token:"range-lab-"+Date.now(),seed:42},c.signal);if(!c.signal.aborted)setEq({key:equityKey,data})}
  catch(error){if(!c.signal.aborted)setEq({key:equityKey,error:String(error)})}finally{if(!c.signal.aborted)setBusy(false)}}
 async function setTop(){try{assign(await call<string>("range_lab",{action:"top",percent}));}catch(e){setD({key,error:String(e)})}}
 async function compact(){try{assign(await call<string>("range_lab",{action:"normalize",range:ranges[active]}))}catch(e){setD({key,error:String(e)})}}
 function chooseCard(c:string){const set=picker==="board"?setBoard:setDead, value=picker==="board"?cards(board):cards(dead);if(!value.includes(c)&&picker==="board"&&value.length>=5)return;set((value.includes(c)?value.filter(x=>x!==c):[...value,c]).join(" "))}
 const current=dist?.combos.filter(c=>c.cls===selected)??[];
 const matched=(c:Combo)=>{const [kind,name]=highlight.split(":");return kind==="made"?c.made===name:kind==="structure"?c.structure===name:kind==="kicker"?c.kicker_type===name:kind==="draw"?c.tags.includes(name):false};
 const list=dist?.combos.filter(c=>matched(c)&&c.available&&c.weight>0)??[];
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
  <div className="rl-playerbar">{ranges.map((_,i)=><span key={i}><button className="btn" aria-pressed={i===active} onClick={()=>{setActive(i);setHighlight("");drag.current=null}}>{cn(i)}</button>{i>=2&&<button className="btn rl-remove" onClick={()=>{setRanges(v=>v.filter((_,j)=>i!==j));setLabels(v=>v.filter((_,j)=>i!==j));setActive(0)}}>×</button>}</span>)}{ranges.length<9&&<button className="btn" onClick={()=>{setRanges(v=>[...v,""]);setLabels(v=>[...v,playerName(ranges.length)]);setActive(ranges.length)}}>+ {tr("Player","Игрок")}</button>}</div>
  <div className="rl-columns">
   <div className="panel rl-editor">
    <div className="rl-controls"><label>{tr("Weight %","Вес %")} <input type="number" min={0} max={100} value={brush} onChange={e=>setBrush(Math.max(0,Math.min(100,+e.target.value)))}/></label>
     <button className="btn" aria-pressed={mode==="paint"} onClick={()=>setMode("paint")}>{tr("Paint","Выбор")}</button><button className="btn" aria-pressed={mode==="erase"} onClick={()=>setMode("erase")}>{tr("Erase","Исключить")}</button>
     <button className="btn" disabled={!dist} onClick={()=>paint(classes.filter(x=>x.length===2),mode==="paint"?brush/100:0)}>{tr("Pairs","Пары")}</button><button className="btn" disabled={!dist} onClick={()=>paint(classes.filter(x=>x.endsWith("s")),mode==="paint"?brush/100:0)}>{tr("Suited","Suited")}</button><button className="btn" disabled={!dist} onClick={()=>paint(classes.filter(x=>x.endsWith("o")),mode==="paint"?brush/100:0)}>Offsuit</button><button className="btn" onClick={()=>assign(mode==="erase"?"":brush===100?"random":"random:"+brush)}>{tr("All","Все")}</button><button className="btn" onClick={()=>assign("")}>{tr("Clear","Очистить")}</button>
    </div>
    <div className="rl-matrix">{classes.map(c=>{const cell=dist?.classes[c]; const total=c.length===2?6:c.endsWith("s")?4:12;const hit=highlight&&list.some(x=>x.cls===c);return <button key={c} aria-label={c} aria-pressed={!!cell?.original} data-highlight={hit?"yes":undefined} data-selected={selected===c} style={{"--weight":(cell?.original??0)/total,"--available":(cell?.available??0)/total} as React.CSSProperties} title={cell?c+" · "+fmt(cell.available)+"/"+fmt(cell.original)+" "+tr("available/source","доступно/исходный") :c} onPointerDown={e=>{if(e.button===0&&dist)drag.current={combos:dist.combos,classes:new Set([c]),moved:false,value:mode==="paint"?brush/100:0}}}
 onPointerEnter={e=>{const b=drag.current;if(!b||!(e.buttons&1)||b.classes.has(c))return;b.classes.add(c);b.moved=true;paint([...b.classes],b.value,b.combos)}}
 onClick={()=>{setSelected(c);const b=drag.current;drag.current=null;if(!b?.moved)paint([c],mode==="paint"?brush/100:0)}} onContextMenu={e=>{e.preventDefault();setSelected(c)}}>{c}<small>{cell?.original?fmt(cell.available,1):""}</small></button>})}</div>
    <p className="rl-caption">{tr("Click/drag to paint · right-click to inspect · blocked combos retain original weights","ЛКМ / протяжка — вес · ПКМ — комбинации · блокеры не изменяют исходный вес")}</p>
    <div className="rl-totals">{dist? <>{tr("Source","Исходный")}: <b>{dist.original_count}</b> ({fmt(dist.original_weight)}) · {tr("Available","Доступно")}: <b>{dist.available_count}</b> ({fmt(dist.available_weight)} / {dist.legal}) · {fmt(dist.legal?dist.available_weight/dist.legal*100:null)}%</>:tr("Checking…","Проверка…")}</div>
    {d?.key===key&&d.error&&<p role="alert">{local(d.error,ru)}</p>}
    <div className="rl-controls"><label>{tr("Top % (Chen)","Топ % (Chen)")} <input type="number" min={0} max={100} value={percent} onChange={e=>setPercent(+e.target.value)}/></label><button className="btn" title={tr("Chen-style rank heuristic, not a strategy","Эвристика Chen, не стратегия")} onClick={()=>void setTop()}>{tr("Apply","Применить")}</button><button className="btn" onClick={()=>void compact()}>{tr("Compact notation","Свернуть запись")}</button><button className="btn" onClick={e=>{const area=e.currentTarget.closest(".rl-editor")?.querySelector("textarea");if(area){area.focus();area.select();}}}>{tr("Select text","Выделить текст")}</button></div>
    <label className="rl-input">{tr("Range text: QQ+, A5s-A2s, AKs:50, AsKs:0","Диапазон: QQ+, A5s-A2s, AKs:50, AsKs:0")}<textarea value={ranges[active]} onChange={e=>assign(e.target.value)} rows={3}/></label>
    <div className="rl-controls"><input aria-label={tr("Range name","Имя диапазона")} placeholder={tr("Range name","Имя диапазона")} value={preset} onChange={e=>setPreset(e.target.value)}/><button className="btn" disabled={!preset.trim()||!dist} onClick={()=>{const l={...library,[preset.trim()]:ranges[active]};localStorage.setItem(savedKey,JSON.stringify(l));setLibrary(l)}}>{tr("Save","Сохранить")}</button><select value="" onChange={e=>{assign(library[e.target.value]);setPreset(e.target.value)}}><option value="" disabled>{tr("Load range","Загрузить диапазон")}</option>{Object.keys(library).map(k=><option key={k}>{k}</option>)}</select></div>
   </div>
   <div className="panel rl-detail"><h3>{tr("Combination inspector","Комбинации")} · {selected}</h3>
    <div className="rl-combos">{current.map(c=><div key={c.combo} className={c.available?"":"rl-blocked"}><Card card={c.combo.slice(0,2)}/><Card card={c.combo.slice(2)}/><button className="btn" onClick={()=>paint([c.combo],c.weight?0:brush/100)}>{c.weight?fmt(c.weight*100,1)+"%":"+"}</button><input aria-label={c.combo+" weight"} type="number" min={0} max={100} step={5} key={c.combo+":"+c.weight} defaultValue={Math.round(c.weight*100000)/1000} onBlur={e=>{const v=Math.max(0,Math.min(100,+e.target.value))/100;if(v!==c.weight)paint([c.combo],v)}} onKeyDown={e=>{if(e.key==="Enter")e.currentTarget.blur()}}/>{!c.available&&<small>{tr("Blocked","Блок")}</small>}{c.structure&&<small>{n(c.structure)} {c.kicker&&"· "+c.kicker+" ("+n(c.kicker_type??"")+")"}</small>}</div>)}</div>
    <h3>{tr("Board distribution","Попадание в борд")}</h3>{!cards(board).length?<p>{tr("Choose a flop, turn or river","Выберите флоп, тёрн или ривер")}</p>:<>
      {([["Made hands","Готовые руки",dist?.made,"made"],["Pair / trips structure","Структура пар / трипсов",dist?.structures,"structure"],["Kickers (one pair)","Кикеры (одна пара)",dist?.kickers,"kicker"],["Draws (overlap)","Дро (пересекаются)",dist?.draws,"draw"]] as const).map(([e,r,rows,kind])=><div key={e}><h4>{tr(e,r)}</h4>{rows?.map(x=><button className="rl-category" key={x.name} aria-pressed={highlight===kind+":"+x.name} onClick={()=>setHighlight(highlight===kind+":"+x.name?"":kind+":"+x.name)}><i style={{width:fmt(x.percent,2)+"%"}}/><span>{n(x.name)}</span><b>{fmt(x.weight)} · {fmt(x.percent,1)}%</b></button>)}{!rows?.length&&<small>—</small>}</div>)}
      {highlight&&<details open><summary>{n(highlight.split(":")[1])} · {list.length} {tr("combos","комб.")}</summary><div className="rl-matched">{list.map(c=><button key={c.combo} onClick={()=>setSelected(c.cls)}>{c.combo} {fmt(c.weight*100,0)}%</button>)}</div></details>}</>}
   </div>
  <section className="panel rl-equity"><h3>Equity</h3><div className="rl-controls"><label>{tr("MC samples","MC выборок")} <input type="number" min={1000} max={200000} step={5000} value={samples} onChange={e=>setSamples(+e.target.value)}/></label><button className="btn primary" disabled={busy||!desktop} onClick={()=>void run()}>{tr("Calculate","Рассчитать")}</button>{busy&&<button className="btn" onClick={()=>{controller.current?.abort();setBusy(false)}}>{tr("Cancel","Отменить")}</button>}</div>
   {eq?.key===equityKey&&eq.error&&<p role="alert">{local(eq.error,ru)}</p>}
   {result&&<><p>{result.method==="exact"?tr("Exact","Точно"):"Monte Carlo"} · {result.table?tr("exact preflop table","точная префлоп-таблица"):result.iterations+" "+tr("evaluations","вычислений")}</p>{result.bound95!=null&&<small>{tr("95% conservative margin per player","95% консервативная граница на игрока")}: ±{fmt(result.bound95*100)} pp</small>}
    <div className="rl-eq-bar">{result.players.map((p,i)=><span key={i} style={{width:p.equity*100+"%",background:["#357cd9","#cf8659","#5caf83","#9674d8","#b6aa5e"][i%5]}} title={cn(i)+": "+fmt(p.equity*100)+"%"}/>)}</div>
    {result.players.map((p,i)=><div className="rl-eq-row" key={i}><b>{cn(i)}</b><strong>{fmt(p.equity*100)}%</strong><span>{tr("Win","Победа")} {fmt(p.win*100)}% · {tr("Tie","Делёж")} {fmt(p.tie*100)}% · {tr("Loss","Проигрыш")} {fmt(p.loss*100)}%</span>{p.stderr!==null&&<small>SE {fmt(p.stderr*100)} pp</small>}<details><summary>{tr("Per combo","По комбинациям")}</summary><div className="rl-matched">{p.combos.map(c=><span key={c.combo}>{c.combo} {c.equity==null?"—":fmt(c.equity*100)+"%"} {result.method!=="exact"&&"(n="+c.samples+(c.stderr==null?", SE —":", SE "+fmt(c.stderr*100))+")"}</span>)}</div></details></div>)}</>}
  </section>
  </div>
 </section>
}
