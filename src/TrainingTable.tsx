import {useEffect,useState} from "react";
import {Cards} from "./HandReplayer";
import {useLanguage} from "./i18n";
import {matrixClasses} from "./rangeLabUI";
import {pct} from "./strategyModel";
import {grade,frequencies,intervals,misses,type Question,type Session,type Spot,type Answer} from "./trainerModel";

const cards=(q:Question)=>[q.combo.slice(2),q.combo.slice(0,2)];
const rate=(v:number,n:number)=>n?(100*v/n).toFixed(1)+"%":"—";
function Board({q,spot}:{q:Question;spot:Spot}){
 const ru=useLanguage()==="ru",c=spot.context;
 const table=!!(c.hero||c.stack||c.opponents||c.players||c.previous);
 const seats=(c.opponents??"").split(/[,;\n]+/).map(x=>x.trim()).filter(Boolean);
 const seatsOnTable=seats.slice(0,8);
 return <div className="ut-board">
  <div className="ut-situation">{[c.format,c.stage,c.players&&(c.players+(ru?" игр.":" players")),c.description].filter(Boolean).join(" · ")}</div>
  {table?<div className="ut-felt">
    {seatsOnTable.map((seat,i)=>{
     const angle=seatsOnTable.length===1?0:(i/(seatsOnTable.length-1)-.5)*(seatsOnTable.length>5?4.5:3.2);
     return <span key={i} className="ut-seat" title={seat} style={{left:(50+48*Math.sin(angle))+"%",top:(50-48*Math.cos(angle))+"%"}}>{seat}</span>
    })}
    <div className="ut-prior">{[c.previous,c.sizes,seats.slice(8).join(", ")].filter(Boolean).join(" · ")}</div>
    <div className="ut-hole"><Cards list={cards(q)}/></div>
    <span className="ut-seat ut-hero">{["Hero",c.hero,c.stack].filter(Boolean).join(" · ")}</span>
  </div>:<div className="ut-bare"><div className="ut-grid">{matrixClasses.map(h=><span key={h} data-lit={h===q.hand}>{h}</span>)}</div>
   <div><h2>{q.hand}</h2><div className="ut-hole"><Cards list={cards(q)}/></div></div></div>}
 </div>
}
function Reference({spot,a}:{spot:Spot;a:Answer}){
 const ru=useLanguage()==="ru",g=grade(spot,a);
 return <div className="ut-reference" data-allowed={g.allowed} role="status">
   <h3 className={g.allowed?"ut-ok":"ut-bad"}>{g.allowed?(ru?"Действие допустимо":"Action allowed"):(ru?"Действия нет в миксе":"Outside the mix")}</h3>
   {g.matched!==null&&<p className={g.matched?"ut-ok":"ut-warn"}>{g.matched?(ru?"Попадание в RNG":"RNG hit"):(ru?"По RNG выбрано другое действие":"RNG points elsewhere")} · {g.expected?.name}</p>}
   <div className="ut-ruler">{intervals(spot,a).map(x=><i key={x.id} style={{width:pct(x.end-x.begin)+"%",background:x.color}}/>)}
   {a.roll!==null&&<b style={{left:pct(a.roll)+"%"}}/>}</div>
   {intervals(spot,a).map(x=><div key={x.id} className="ut-ref-row" data-picked={x.id===a.choice}>
     <span><i className="ut-dot" style={{background:x.color}}/>{x.name}{x.id===a.choice?" ✓":""}</span><b>{pct(x.end-x.begin)}%</b>
     {a.roll!==null&&x.end>x.begin&&<small>[{pct(x.begin)}, {pct(x.end)})</small>}
   </div>)}
 </div>
}
export function Table({session,questions,answer,finish}:{session:Session;questions:Question[];answer:(a:Answer)=>void;finish:()=>void}){
 const ru=useLanguage()==="ru",[at,setAt]=useState(0);
 const q=questions[at],spot=session.spots[q.id],a=session.answers[at],last=at+1===questions.length;
 const choose=(choice:string)=>{if(!a)answer({...q,choice})};
 const advance=()=>{if(!a)return;if(last)finish();else{setAt(at+1)}};
 useEffect(()=>{
   const key=(e:KeyboardEvent)=>{
     if(e.repeat||e.ctrlKey||e.altKey||e.metaKey||!document.querySelector(".ut-play"))return;
     if(a&&(e.code==="Space"||e.key==="Enter")){e.preventDefault();advance()}
     if(!a&&/^[1-9]$/.test(e.key)&&spot.actions[+e.key-1]){e.preventDefault();choose(spot.actions[+e.key-1].id)}
   };
   window.addEventListener("keydown",key,true);return ()=>window.removeEventListener("keydown",key,true);
 });
 return <div className="ut-play">
   <section className="ut-side">
    <h3>{ru?"Раздача":"Hand"} {at+1} / {questions.length}</h3>
    <progress max={questions.length} value={session.answers.length}/>
    <div className="ut-log">{session.answers.map((r,i)=>{
      const s=session.spots[r.id],g=grade(s,r);
      return <div key={i} title={s.name}><Cards list={cards(r)}/><span>{s.actions.find(x=>x.id===r.choice)?.name}</span><b className={!g.allowed?"ut-bad":g.miss?"ut-warn":"ut-ok"}>{!g.allowed?"×":g.miss?"RNG":"✓"}</b></div>
    }).reverse()}</div>
    <button className="btn" onClick={finish}>{ru?"Завершить":"Finish"}</button>
   </section>
   <section className="ut-center">
    <div className="ut-row"><h2>{spot.name}</h2>{q.roll!==null&&<b className="ut-rng">RNG {pct(q.roll)}</b>}</div>
    <Board q={q} spot={spot}/>
    <div className="ut-choices">{spot.actions.map((x,i)=><button key={x.id} data-answer={x.id} aria-pressed={a?.choice===x.id}
      disabled={!!a} style={{borderBottomColor:x.color}} onClick={()=>choose(x.id)}>{i<9&&<kbd>{i+1}</kbd>}{x.name}</button>)}</div>
   </section>
   <section className="ut-side">
    <h3>{q.hand} · {ru?"Разбор":"Feedback"}</h3>
    {a?<><Reference spot={spot} a={a}/><button className="btn primary ut-next" onClick={advance}>{last?(ru?"Итоги":"Results"):(ru?"Дальше":"Next")} ↵</button></>:
     <div className="ut-prompt">{q.roll===null?(ru?"Выберите любое действие с ненулевой частотой.":"Choose any action with positive frequency."):(ru?"Выберите действие по RNG. Шкала от 0 до 100 идёт в порядке кнопок.":"Match RNG from 0 to 100 in button order.")}<p>{ru?"Частоты откроются после ответа.":"Frequencies appear after your answer."}</p></div>}
   </section>
 </div>
}

export function Results({session,retry,reset}:{session:Session;retry:(q:Question[])=>void;reset:()=>void}){
 const ru=useLanguage()==="ru",{answers,spots}=session;
 const grades=answers.map(a=>grade(spots[a.id],a)),wrong=misses(session);
 const ok=grades.filter(g=>g.allowed).length,rng=grades.filter(g=>g.matched!==null),hit=rng.filter(g=>g.matched).length;
 const [i,setI]=useState(()=>Math.max(0,grades.findIndex(g=>g.miss)));
 const a=answers[i],spot=spots[a.id];
 const rows=frequencies(spot,answers.filter(r=>r.id===a.id));
 return <div className="ut-results">
  <section className="ut-side">
   <h3>{ru?"Решения":"Decisions"} · {answers.length}</h3>
   <div className="ut-scroll">{answers.map((r,j)=><button className="ut-result-choice" key={j} aria-pressed={i===j} onClick={()=>setI(j)}>
    <Cards list={cards(r)}/><span>{spots[r.id].name}<small>{spots[r.id].actions.find(x=>x.id===r.choice)?.name}</small></span>
    <b className={!grades[j].allowed?"ut-bad":grades[j].miss?"ut-warn":"ut-ok"}>{!grades[j].allowed?"×":grades[j].miss?"RNG":"✓"}</b>
   </button>)}</div>
  </section>
  <section className="ut-center ut-analysis">
   <h2>{ru?"Итоги тренировки":"Training results"}</h2>
   <div className="ut-summary"><span>{ru?"Допустимые действия":"Allowed actions"}<b>{ok} / {answers.length} · {rate(ok,answers.length)}</b></span>
    {!!rng.length&&<span>{ru?"Совпадение с RNG":"RNG hits"}<b>{hit} / {rng.length} · {rate(hit,rng.length)}</b></span>}</div>
   <h3>{spot.name} · {ru?"Смешанные решения":"Mixed hands"} ({rows[0].n})</h3>
   {!rows[0].n?<p>{ru?"В этой ситуации выпали только чистые действия.":"Only pure decisions dealt here."}</p>:
    <div className="ut-scroll"><table><thead><tr><th>{ru?"Действие":"Action"}</th><th>{ru?"Выбор":"Actual"}</th><th>{ru?"Эталон":"Target"}</th><th>{ru?"Разница, п. п.":"Gap, pp"}</th></tr></thead>
    <tbody>{rows.map(x=><tr key={x.action.id}><td><i className="ut-dot" style={{background:x.action.color}}/>{x.action.name}</td><td>{rate(x.count,x.n)}</td><td>{rate(x.target,x.n)}</td><td>{(100*(x.count-x.target)/x.n).toFixed(1)}</td></tr>)}</tbody></table>
    <p>{ru?"Эталон усреднён по выпавшим смешанным комбинациям. На короткой дистанции доли могут заметно отличаться.":"Target averaged over the mixed combos dealt. Small samples can vary widely."}</p></div>}
   <div className="ut-row"><button className="btn" onClick={reset}>{ru?"Новая тренировка":"New session"}</button>
    <button className="btn primary ut-retry" disabled={!wrong.length} onClick={()=>retry(wrong)}>{ru?"Повторить ошибки":"Retry misses"} · {wrong.length}</button></div>
  </section>
  <section className="ut-side"><h3>{a.hand}{a.roll!==null?" · RNG "+pct(a.roll):""}</h3><div className="ut-hole"><Cards list={cards(a)}/></div><Reference spot={spot} a={a}/></section>
 </div>
}
